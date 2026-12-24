#!/usr/bin/env python3
"""The neon sign of the Mage Portals window.

    python art/mp_art.py            writes
        art/export/mp_title.png               the neon "Mage Portals" sign (make_media.py turns it into MageSuite/Media/fc_mp_title.tga)

Needs the packages and the fonts of art/du_art.py. The window itself reuses the scene and glass table of the Dungeon Upgrades window (like Mage Reagents and Mage Library).
"""
import os, sys
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
EXP = ROOT + '/art/export'


def title():
    from du_art import neon_title, K
    pink, cyan = (1.0, 0.18, 0.62), (0.2, 0.9, 1.0)
    t = neon_title([('Mage ', pink, (1.0, 0.82, 0.92)), ('Portals', cyan, (0.85, 1.0, 1.0))])
    vis = t[70 * K:(70 + 128) * K]
    os.makedirs(EXP, exist_ok=True)
    cv2.imwrite(EXP + '/mp_title.png', (np.clip(vis[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8))
    print('title', vis.shape, 'logical width', vis.shape[1] / K)


if __name__ == '__main__':
    title()
