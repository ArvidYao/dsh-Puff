#!/usr/bin/env python3
"""千层酥 · 阴影工具：从原图提取真实阴影 → 归属到物体 → 清理噪点 → 输出独立阴影层。

依赖 numpy scipy opencv-python Pillow。
核心约定：阴影层 = 纯黑 RGB + alpha（Normal 混合），放在对应物体同组的下面。
"""
import numpy as np
import cv2
from scipy import ndimage


def masked_blur(v, mask, sigma):
    m = mask.astype(np.float32)
    return ndimage.gaussian_filter(v * m, sigma) / np.maximum(ndimage.gaussian_filter(m, sigma), 1e-3)


def extract_shadow(src_rgb, comp_rgb, obj_mask, sigma=80.0, t0=0.035, t1=0.85, gain=0.9,
                   max_dist=200, med=5, blur=1.6):
    """局部基线法提取阴影 alpha。

    src_rgb : 带真实阴影的原图 (H,W,3)
    comp_rgb: 无阴影合成 = 空环境背景 + 物体层 (H,W,3)  ← 与 src 同亮度尺度
    obj_mask: 所有物体并集 bool (H,W)
    返回 float32 alpha (H,W)
    """
    ls = src_rgb.mean(axis=2)
    lc = comp_rgb.mean(axis=2)
    U = obj_mask.astype(bool)
    r = np.where(U, 1.0, ls / np.maximum(lc, 1.0))
    base = masked_blur(r, ~U, sigma)
    shade = np.where(U, 0.0, 1.0 - r / np.maximum(base, 1e-3))
    sh = ndimage.gaussian_filter(ndimage.median_filter(shade, size=med), blur)
    a = np.clip((sh - t0) / (t1 - t0), 0, 1) * gain
    a[U] = 0
    if max_dist is not None:
        dist = ndimage.distance_transform_edt(~U)
        a[dist > max_dist] = 0
    a[a < 0.01] = 0
    return a.astype(np.float32)


def assign_owner(alpha, owner_masks, dilate=0):
    """按最近物体把阴影 alpha 分到各 owner。owner_masks: dict[name->bool mask]。

    重要：传入 **原始可见 mask**（补全前），不要用 amodal 补全后的 mask。
    返回 dict[name->float32 alpha]
    """
    names = list(owner_masks)
    labels = np.zeros(alpha.shape, np.int32)
    for i, n in enumerate(names, 1):
        m = owner_masks[n]
        if dilate:
            m = cv2.dilate(m.astype(np.uint8), np.ones((2 * dilate + 1,) * 2, np.uint8)) > 0
        labels[m] = i
    idx = ndimage.distance_transform_edt(labels == 0, return_distances=False, return_indices=True)
    nearest = labels[idx[0], idx[1]]
    return {n: (alpha * (nearest == i)).astype(np.float32) for i, n in enumerate(names, 1)}


def clean_shadow(alpha, mode='product', floor_y=None, min_area=2000, keep_mean=0.2, min_mean=0.03):
    """按连通域清理阴影噪点/孤岛残片。

    mode='product' : 只保留台面上的阴影（需给 floor_y=地面线 y）；area>=min_area 或 (area>=400 且 mean>min_mean)
    mode='object'  : 只保留强阴影（area>=3000 且 mean>=keep_mean）或 mean>=0.3
    mode='generic' : 只删面积 < min_area 的小碎块
    返回清理后的 alpha（float32，0..1）
    """
    a = alpha.copy().astype(np.float32)
    lab, k = ndimage.label(a > 0.015)
    keep = np.zeros_like(a)
    for i in range(1, k + 1):
        m = lab == i
        area = int(m.sum())
        mean = float(a[m].mean())
        if mode == 'product':
            ys = np.where(m)[0]
            ok_y = (floor_y is None) or (float(ys.mean()) > floor_y)
            ok = ok_y and (area >= min_area or (area >= 400 and mean > min_mean))
        elif mode == 'object':
            ok = (area >= 3000 and mean >= keep_mean) or mean >= 0.3
        else:
            ok = area >= min_area
        if ok:
            keep[m] = 1.0
    return a * keep


if __name__ == '__main__':
    # 自检：合成一个 100x100 场景：背景亮 200，物体区域 50，阴影(暗 50%)在物体下方
    rng = np.random.default_rng(0)
    H = W = 100
    bg = np.full((H, W, 3), 200.0, np.float32)
    obj = np.zeros((H, W), bool); obj[20:40, 30:70] = True
    shadow = np.zeros((H, W), np.float32); shadow[40:60, 30:80] = 1.0
    shadow = ndimage.gaussian_filter(shadow, 1.5)
    src = bg * (1 - 0.5 * shadow[:, :, None]); src[obj] = 50.0
    comp = bg.copy(); comp[obj] = 50.0
    a = extract_shadow(src, comp, obj, sigma=20, max_dist=40)
    assert a.max() > 0.2, a.max()
    owners = {'obj': obj}
    part = assign_owner(a, owners)['obj']
    clean = clean_shadow(part, mode='object', keep_mean=0.05)
    assert clean.max() > 0.2
    # product 模式：centroid 在 floor_y 之下才保留
    kept = clean_shadow(part, mode='product', floor_y=30)
    assert kept.max() > 0.2, kept.max()
    dropped = clean_shadow(part, mode='product', floor_y=60)
    assert dropped.max() == 0, dropped.max()
    print('shadow_tools self-check OK: max alpha', round(float(a.max()), 3))
