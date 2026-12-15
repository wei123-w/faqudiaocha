# -*- coding: utf-8 -*-
"""林地样地与木材装载的独立计算工具。"""

import math
from collections import defaultdict


AREA_TO_SQUARE_METERS = {"平方米": 1.0, "亩": 666.6666666667, "公顷": 10000.0}


def _positive(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label}必须是数字。")
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label}必须大于零。")
    return number


def area_to_square_meters(area, unit):
    if unit not in AREA_TO_SQUARE_METERS:
        raise ValueError("不支持的面积单位。")
    return _positive(area, "标准地面积") * AREA_TO_SQUARE_METERS[unit]


def tree_volume(species, diameter_cm, height_m, formulas):
    """使用传入的只读系数副本估算单株材积，系数不写回原系统。"""
    diameter = _positive(diameter_cm, "胸径")
    height = _positive(height_m, "树高")
    if diameter >= 200 or height > 100:
        raise ValueError("胸径或树高超出可计算范围，请核对单位和值。")
    species_key = str(species or "").strip()
    aliases = {"杂木": "软阔", "软阔类": "软阔", "其他软阔": "软阔", "尾叶桉": "桉树", "巨桉": "桉树", "其他桉树": "桉树"}
    lookup = aliases.get(species_key, species_key)
    formula = (formulas or {}).get(lookup)
    if not formula or formula.get("type") != "binary":
        raise ValueError(f"当前没有“{species_key}”对应的二元材积参数，请先配置模型。")
    a, b, c = (float(formula[key]) for key in ("a", "b", "c"))
    volume = a * diameter ** b * height ** c
    if not math.isfinite(volume) or volume <= 0:
        raise ValueError("材积计算结果无效，请检查模型参数。")
    return volume


def calculate_stand(area, area_unit, trees, formulas):
    """trees 为树种、胸径、树高、株数构成的径阶或逐木列表。"""
    area_m2 = area_to_square_meters(area, area_unit)
    total_count = 0.0
    total_volume = 0.0
    species_summary = {}
    diameter_classes = defaultdict(lambda: {"count": 0.0, "basal_area": 0.0, "volume": 0.0})
    details = []
    for index, tree in enumerate(trees, 1):
        count = _positive(tree.get("count", 1), f"第{index}行株数")
        if not count.is_integer():
            raise ValueError(f"第{index}行株数必须是整数。")
        species = str(tree.get("species", "杉木")).strip() or "杉木"
        diameter = _positive(tree.get("diameter"), f"第{index}行胸径")
        height = _positive(tree.get("height"), f"第{index}行树高")
        unit_volume = tree_volume(species, diameter, height, formulas)
        volume = unit_volume * count
        basal_area = math.pi * (diameter / 200.0) ** 2
        diameter_class = int((diameter + 1.0) // 2.0 * 2)
        details.append({"species": species, "diameter": diameter, "height": height, "diameter_class": diameter_class, "basal_area": basal_area, "count": count, "unit_volume": unit_volume, "total_volume": volume})
        total_count += count
        total_volume += volume
        class_row = diameter_classes[diameter_class]
        class_row["count"] += count
        class_row["basal_area"] += basal_area * count
        class_row["volume"] += volume
        bucket = species_summary.setdefault(species, {"count": 0.0, "volume": 0.0})
        bucket["count"] += count
        bucket["volume"] += volume
    if not total_count:
        raise ValueError("请至少录入一行有效树木数据。")
    area_mu = area_m2 / AREA_TO_SQUARE_METERS["亩"]
    area_ha = area_m2 / AREA_TO_SQUARE_METERS["公顷"]
    total_basal_area = sum(row["basal_area"] for row in diameter_classes.values())
    class_summary = [
        {
            "diameter_class": diameter_class,
            "count": values["count"],
            "unit_basal_area": math.pi * (diameter_class / 200.0) ** 2,
            "basal_area": values["basal_area"],
            "volume": values["volume"],
        }
        for diameter_class, values in sorted(diameter_classes.items())
    ]
    return {
        "area_m2": area_m2, "area_mu": area_mu, "area_ha": area_ha,
        "tree_count": total_count, "trees_per_mu": total_count / area_mu,
        "trees_per_ha": total_count / area_ha, "volume": total_volume,
        "volume_per_mu": total_volume / area_mu, "volume_per_ha": total_volume / area_ha,
        "basal_area": total_basal_area, "basal_area_per_mu": total_basal_area / area_mu,
        "basal_area_per_ha": total_basal_area / area_ha,
        "average_diameter": sum(x["diameter"] * x["count"] for x in details) / total_count,
        "average_height": sum(x["height"] * x["count"] for x in details) / total_count,
        "species": species_summary, "details": details, "diameter_classes": class_summary,
    }


def log_volume(length_m, large_diameter_cm, small_diameter_cm, count=1):
    """按两端断面积平均法估算原木材积，直径以厘米输入。"""
    length = _positive(length_m, "木段长度")
    large = _positive(large_diameter_cm, "大头直径") / 100.0
    small = _positive(small_diameter_cm, "小头直径") / 100.0
    quantity = _positive(count, "根数")
    if not quantity.is_integer():
        raise ValueError("根数必须是整数。")
    if large > 3 or small > 3 or small > large:
        raise ValueError("请核对原木两端直径，单位应为厘米且小头不大于大头。")
    one = math.pi * length * (large ** 2 + small ** 2) / 8.0
    return one * quantity


def diameter_count_volume(length_m, diameter_cm, count):
    """按单一径阶直径和统一长度估算圆柱体积。"""
    length = _positive(length_m, "统一木段长度")
    diameter = _positive(diameter_cm, "径阶直径") / 100.0
    quantity = float(count)
    if diameter > 3:
        raise ValueError("径阶直径超出范围，请确认输入单位为厘米。")
    if not math.isfinite(quantity) or quantity < 0 or not quantity.is_integer():
        raise ValueError("根数必须是非负整数。")
    return math.pi * (diameter ** 2) / 4.0 * length * quantity


def truck_space_volume(length_m, width_m, height_m):
    return _positive(length_m, "车厢长度") * _positive(width_m, "车厢宽度") * _positive(height_m, "装载高度")


def net_weight_tons(gross_kg, tare_kg):
    gross = float(gross_kg)
    tare = float(tare_kg)
    if not math.isfinite(gross) or not math.isfinite(tare) or gross < 0 or tare < 0:
        raise ValueError("毛重和皮重必须是有效的非负数字。")
    if gross < tare:
        raise ValueError("毛重不能小于皮重。")
    return (gross - tare) / 1000.0
