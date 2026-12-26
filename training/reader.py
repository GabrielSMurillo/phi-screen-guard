"""The line reader: a small convolution network over crops of one text line."""

import torch
from torch import nn

from phi_screen_guard.lines import CROP_H, CROP_W, LINE, TOP

W, H = 1280, 800


def cut(pixels: torch.Tensor, tiles: torch.Tensor, width: int = CROP_W) -> torch.Tensor:
    """Gray crops from one screen. This runs inside the ONNX file, so Python and the browser get the same crops."""
    gray = (pixels * torch.tensor([0.299, 0.587, 0.114], device=pixels.device)[None, :, None, None]).sum(1, keepdim=True)
    x = tiles[:, 0:1] + (torch.arange(width, device=pixels.device) + 0.5)[None] / tiles[:, 2:3]
    y = tiles[:, 1:2] + (torch.arange(CROP_H, device=pixels.device) + 0.5)[None] / tiles[:, 2:3]
    # All crops in one tall grid: the screen is then read once and not copied for each crop.
    gx = (2 * x / W - 1)[:, None].expand(-1, CROP_H, -1).reshape(1, -1, width)
    gy = (2 * y / H - 1)[:, :, None].expand(-1, -1, width).reshape(1, -1, width)
    return nn.functional.grid_sample(gray, torch.stack([gx, gy], -1), align_corners=False).reshape(-1, 1, CROP_H, width)


def even(crops: torch.Tensor) -> torch.Tensor:
    """Same contrast for every line."""
    band = crops[:, :, TOP:TOP + LINE]
    mean = band.mean((2, 3), keepdim=True)
    return ((crops - mean) / (((band - mean) ** 2).mean((2, 3), keepdim=True).sqrt() + 0.03)).clamp(-6, 6)


def conv(a: int, b: int, stride) -> nn.Sequential:
    return nn.Sequential(nn.Conv2d(a, b, 3, stride, 1, bias=False), nn.BatchNorm2d(b), nn.SiLU())


class Block(nn.Module):
    def __init__(self, c: int):
        super().__init__()
        self.f = nn.Sequential(conv(c, c, 1), nn.Conv2d(c, c, 3, 1, 1, bias=False), nn.BatchNorm2d(c))

    def forward(self, x):
        return nn.functional.silu(x + self.f(x))


class Along(nn.Module):
    """Looks along the line, further with each dilation."""

    def __init__(self, c: int, d: int):
        super().__init__()
        self.f = nn.Sequential(nn.Conv1d(c, c, 5, padding=2 * d, dilation=d, bias=False), nn.BatchNorm1d(c), nn.SiLU(),
                               nn.Conv1d(c, c, 1, bias=False), nn.BatchNorm1d(c))

    def forward(self, x):
        return nn.functional.silu(x + self.f(x))


class Reader(nn.Module):
    def __init__(self):
        super().__init__()
        self.look = nn.Sequential(conv(1, 24, 2), conv(24, 48, 2), Block(48), conv(48, 96, (2, 1)), Block(96),
                                  conv(96, 160, (2, 1)), nn.Conv2d(160, 160, (3, 1)), nn.SiLU())
        self.along = nn.Sequential(*[Along(160, d) for d in (1, 2, 4, 8, 1, 2, 4, 8)], nn.Conv1d(160, 1, 1))

    def forward(self, crops):
        """One logit for every 4 columns."""
        return self.along(self.look(even(crops)).squeeze(2)).squeeze(1)


class OnScreen(nn.Module):
    def __init__(self, reader: Reader):
        super().__init__()
        self.reader = reader

    def forward(self, pixels, tiles):
        return self.reader(cut(pixels, tiles))
