"""SignNet, the network that names a sign.

Input   32 moments of a movement, each described by 288 numbers (features.py)
Output  one score for each of the 788 signs, and one for "this is no sign"

1. Convolutions look at a few neighbouring moments. They find small movements such as "the hand opens".
2. Attention looks at the whole sign. It connects moments that are far apart: first the forehead, then the chest.
3. The result is one vector of 256 numbers. Every sign has a vector of its own, and the nearest one wins (cosine
   similarity). That is why the user can add a sign without new training: its recording becomes one more vector.

The network has about 2.5 million weights (10 MB), small enough for a laptop without a graphics card.
The short names of the layers are the names inside the trained files, so they cannot be changed.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils.fusion import fuse_conv_bn_eval

from .features import DIM


class Res(nn.Module):
    """Two convolutions along time and a shortcut around them.

    g, h: a gate that can turn whole channels up or down (squeeze and excitation).
    drop: during training the block is sometimes left out, so the network does not depend on a single one.
    """

    def __init__(self, a, b, stride=1, k=3, drop=0.0):
        super().__init__()
        self.c1, self.n1 = nn.Conv1d(a, b, k, stride, k // 2, bias=False), nn.BatchNorm1d(b)
        self.c2, self.n2 = nn.Conv1d(b, b, 3, 1, 1, bias=False), nn.BatchNorm1d(b)
        self.g, self.h = nn.Conv1d(b, b // 8, 1), nn.Conv1d(b // 8, b, 1)
        self.drop = drop
        self.sk = None
        if stride > 1 or a != b:
            shorter = nn.AvgPool1d(stride, stride) if stride > 1 else nn.Identity()
            self.sk = nn.Sequential(shorter, nn.Conv1d(a, b, 1, bias=False), nn.BatchNorm1d(b))

    def forward(self, x):
        y = F.relu(self.n1(self.c1(x)), inplace=True)
        y = self.n2(self.c2(y))
        y = y * torch.sigmoid(self.h(F.relu(self.g(y.mean(2, keepdim=True)), inplace=True)))
        if self.training and self.drop:
            y = y * (torch.rand(len(y), 1, 1) >= self.drop) / (1 - self.drop)
        return F.relu((x if self.sk is None else self.sk(x)) + y)


class Attn(nn.Module):
    """One transformer layer: every moment looks at all other moments of the sign."""

    def __init__(self, d, heads, drop):
        super().__init__()
        self.h, self.p = heads, drop
        self.ln = nn.LayerNorm(d)
        self.q = nn.Linear(d, 3 * d, bias=False)  # question, key and value in one step
        self.o = nn.Linear(d, d)
        self.l2 = nn.LayerNorm(d)
        self.f = nn.Sequential(nn.Linear(d, 2 * d), nn.ReLU(inplace=True), nn.Dropout(drop), nn.Linear(2 * d, d))

    def forward(self, x):
        n, moments, d = x.shape
        q, k, v = self.q(self.ln(x)).view(n, moments, 3, self.h, d // self.h).permute(2, 0, 3, 1, 4)
        y = F.scaled_dot_product_attention(q, k, v, dropout_p=self.p if self.training else 0.0)
        x = x + self.o(y.transpose(1, 2).reshape(n, moments, d))
        return x + self.f(self.l2(x))


class Conv(nn.Module):
    """A Conv1d for the app: the same numbers, calculated in the way that an ordinary processor does fastest."""

    def __init__(self, conv):
        super().__init__()
        weight = conv.weight.detach()[:, :, None].contiguous(memory_format=torch.channels_last)
        self.weight, self.bias = nn.Parameter(weight), conv.bias
        self.stride, self.padding = (1, conv.stride[0]), (0, conv.padding[0])

    def forward(self, x):
        return F.conv2d(x[:, :, None], self.weight, self.bias, self.stride, self.padding)[:, :, 0]


def faster(net):
    """Prepares a trained network for the app. Every BatchNorm becomes a part of the convolution before it. The answers
    stay the same up to rounding (0.000001), in about 20% less time. Not for training."""
    net.eval()
    for m in net.modules():
        if isinstance(m, Res):
            m.c1, m.n1 = Conv(fuse_conv_bn_eval(m.c1, m.n1)), nn.Identity()
            m.c2, m.n2 = Conv(fuse_conv_bn_eval(m.c2, m.n2)), nn.Identity()
            if m.sk is not None:
                m.sk[1], m.sk[2] = fuse_conv_bn_eval(m.sk[1], m.sk[2]), nn.Identity()
    net.stem[2], net.stem[3] = fuse_conv_bn_eval(net.stem[2], net.stem[3]), nn.Identity()
    return net


class SignNet(nn.Module):
    def __init__(self, classes, d=144, emb=256, drop=0.08, p=0.35, scale=22.0):
        super().__init__()
        self.cfg = dict(classes=classes, d=d, emb=emb, drop=drop, p=p, scale=scale)
        e = int(d * 1.5) // 8 * 8
        self.stem = nn.Sequential(
            nn.BatchNorm1d(DIM),
            nn.Dropout1d(0.05),
            nn.Conv1d(DIM, d, 1, bias=False),
            nn.BatchNorm1d(d),
            nn.ReLU(inplace=True),
        )
        self.body = nn.Sequential(
            Res(d, d, 1, 3, 0),
            Res(d, e, 2, 5, drop),  # 32 moments -> 16
            Res(e, e, 1, 3, drop),
            Res(e, e, 2, 5, drop),  # 16 -> 8
        )
        self.pos = nn.Parameter(torch.randn(1, 16, e) * 0.02)  # tells the attention which moment is which
        self.at = nn.Sequential(Attn(e, 4, 0.1), Attn(e, 4, 0.1))
        self.ln = nn.LayerNorm(e)
        self.att = nn.Linear(e, 3)
        self.e = nn.Linear(e * 5, emb, bias=False)
        self.en = nn.BatchNorm1d(emb)
        self.dp = nn.Dropout(p)
        self.scale = scale
        self.w = nn.Parameter(torch.randn(classes, emb) * 0.05)  # one vector for every sign

    def lower(self, x):
        """The convolutions: movement -> 8 moments with 216 numbers each."""
        return self.body(self.stem(x.transpose(1, 2))).transpose(1, 2)

    def upper(self, y):
        """The layers above them: attention, summary and vector. Only these learn when the user adds a sign (finetune.py)."""
        y = self.ln(self.at(y + self.pos[:, : y.shape[1]]))
        # Five summaries of the whole sign: three weighted means that the network chooses, the mean and the maximum.
        a = torch.softmax(self.att(y), 1)
        z = torch.cat([torch.einsum('btk,btd->bkd', a, y).flatten(1), y.mean(1), y.amax(1)], 1)
        return self.en(self.e(self.dp(z)))

    def embed(self, x):
        """Movement -> its vector."""
        return self.upper(self.lower(x))

    def forward(self, x):
        return self.scale * F.normalize(self.embed(x), dim=1) @ F.normalize(self.w, dim=1).T
