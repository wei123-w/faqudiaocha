import json
import os

class Calculator:
    def __init__(self, config_path=None, app_config=None):
        self.app_config = app_config
        if app_config is not None:
            config_path = app_config.formulas_path
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config", "formulas.json")
        self.config_path = config_path
        self.formulas = self.load_formulas()

    def reload_formulas(self):
        self.formulas = self.load_formulas()

    def load_formulas(self):
        # 精确拟合系数（基于广西田林县标准地数据）
        default_formulas = {
            "杉木": {
                "type": "binary",
                "a": 0.0000657380,
                "b": 1.770779,
                "c": 1.067907,
                "output_rates": {
                    "6": 36.28,
                    "8": 46.95,
                    "10": 61.49,
                    "12": 65.7,
                    "14": 71.1,
                    "16": 74.3,
                    "18": 76.8,
                    "20": 78.5,
                    "22": 80.0,
                    "24": 81.5,
                    "26": 82.5,
                    "28": 83.5,
                    "30": 84.5,
                    "32": 85.5,
                    "34": 86.5,
                    "36": 87.5,
                    "38": 88.5,
                    "40": 89.5,
                    "default": 75.0
                },
                "spec_rates": {
                    "6": 0.0,
                    "8": 11.45,
                    "10": 41.50,
                    "12": 60.0,
                    "14": 69.50,
                    "16": 73.80,
                    "18": 76.30,
                    "20": 78.0,
                    "22": 80.0,
                    "24": 82.0,
                    "26": 83.0,
                    "28": 84.0,
                    "30": 85.0,
                    "default": 75.0
                }
            },
            "松木": {
                "type": "binary",
                "a": 0.0000714030,
                "b": 1.86701114,
                "c": 0.90159158,
                "output_rates": {
                    "default": 65.0
                },
                "spec_rates": {
                    "default": 60.0
                }
            },
            "桉树": {
                "type": "binary",
                "a": 0.0000819804,
                "b": 1.830834,
                "c": 0.871289,
                "output_rates": {
                    "6": 58.42,
                    "8": 50.7,
                    "10": 64.82,
                    "12": 71.17,
                    "14": 75.05,
                    "16": 77.31,
                    "18": 79.0,
                    "20": 80.5,
                    "22": 82.0,
                    "24": 83.5,
                    "26": 84.5,
                    "28": 85.5,
                    "30": 86.5,
                    "default": 80.0
                },
                "spec_rates": {
                    "6": 0.0,
                    "8": 18.0,
                    "10": 35.0,
                    "12": 55.0,
                    "14": 70.0,
                    "16": 75.0,
                    "18": 77.0,
                    "20": 79.0,
                    "22": 81.0,
                    "24": 82.0,
                    "26": 83.0,
                    "28": 84.0,
                    "30": 85.0,
                    "default": 75.0
                }
            },
            "软阔": {
                "type": "binary",
                "a": 0.0000614520,
                "b": 1.87356,
                "c": 0.962315,
                "output_rates": {
                    "6": 22.0,
                    "8": 32.0,
                    "10": 42.0,
                    "12": 48.0,
                    "14": 52.0,
                    "16": 55.0,
                    "18": 58.0,
                    "20": 60.0,
                    "22": 62.0,
                    "24": 64.0,
                    "26": 66.0,
                    "28": 68.0,
                    "30": 70.0,
                    "32": 72.0,
                    "34": 74.0,
                    "36": 76.0,
                    "default": 65.0
                },
                "spec_rates": {
                    "6": 0.0,
                    "8": 5.0,
                    "10": 15.0,
                    "12": 30.0,
                    "14": 40.0,
                    "16": 45.0,
                    "18": 50.0,
                    "20": 52.0,
                    "22": 55.0,
                    "24": 58.0,
                    "26": 60.0,
                    "28": 62.0,
                    "30": 65.0,
                    "default": 55.0
                }
            }
        }
        
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return default_formulas
        return default_formulas

    def calculate_single_volume(self, species, diameter, height):
        """计算单株材积 V = a * D^b * H^c"""
        # 针对桉树专项模块，若传入特定的 species 名则使用对应公式
        if species == "尾叶桉":
            v = 0.0000771048 * (diameter ** 1.76419231) * (height ** 0.96106529)
            return round(v, 4)
        elif species == "巨桉":
            v = 0.0000771048 * (diameter ** 1.76419231) * (height ** 0.96106529)
            return round(v, 4)
        
        formula = self.formulas.get(species, self.formulas.get("杉木"))
        if formula["type"] == "binary":
            v = formula["a"] * (diameter ** formula["b"]) * (height ** formula["c"])
            return round(v, 4)
        return 0.0

    def get_output_rate(self, species, diameter):
        """根据径阶获取出材率（返回百分比值）"""
        lookup_species = species
        if species in ["尾叶桉", "巨桉", "其他桉树"]:
            lookup_species = "桉树"
        if species in ["其他软阔", "杂木", "软阔类"]:
            lookup_species = "软阔"
            
        formula = self.formulas.get(lookup_species, self.formulas.get("杉木"))
        rates = formula.get("output_rates", {})
        # 计算径阶（向上取整到最近的偶数）
        d_class = str(int(round(diameter / 2) * 2))
        rate = rates.get(d_class, rates.get("default", 65.0))
        # 返回小数形式（0-1）
        return rate / 100.0
    
    def get_spec_rate(self, species, diameter):
        """根据径阶获取规格材率（返回百分比值）"""
        lookup_species = species
        if species in ["尾叶桉", "巨桉", "其他桉树"]:
            lookup_species = "桉树"
        if species in ["其他软阔", "杂木", "软阔类"]:
            lookup_species = "软阔"
            
        formula = self.formulas.get(lookup_species, self.formulas.get("杉木"))
        rates = formula.get("spec_rates", {})
        d_class = str(int(round(diameter / 2) * 2))
        rate = rates.get(d_class, rates.get("default", 60.0))
        return rate / 100.0

    def calculate_batch(self, basic_info, survey_data):
        """
        批量计算
        survey_data: list of dicts with {'diameter_class', 'height', 'count_used', 'count_half', 'count_fuel', 'samples'}
        """
        results = []
        total_volume_in_plot = 0.0
        total_output_in_plot = 0.0
        species = basic_info.get('species', '杉木')
        plot_area = float(basic_info.get('plot_area', 600.0))
        total_area = float(basic_info.get('小班面积(公顷)', basic_info.get('total_area', 1.0)))
        
        for row in survey_data:
            d_class = float(row['diameter_class'])
            # 逐行检尺树种：优先使用行内树种，否则使用基本信息中的优势树种
            row_species = row.get('species', '') or row.get('检尺树种', '') or species
            
            # 计算平均高：优先从 samples (UI 传入) 或 胸径1-3/树高1-3 (DBF 传入) 计算
            samples = row.get('samples', [])
            if not samples:
                # 兼容两种字段名格式：D1/H1 或 胸径1/树高1
                for i in range(1, 4):
                    # 尝试 D{i}/H{i} 格式
                    d_key, h_key = f'D{i}', f'H{i}'
                    if row.get(d_key) and row.get(h_key):
                        try:
                            samples.append((float(row[d_key]), float(row[h_key])))
                        except:
                            pass
                    # 尝试 胸径{i}/树高{i} 格式
                    d_key2, h_key2 = f'胸径{i}', f'树高{i}'
                    if row.get(d_key2) and row.get(h_key2):
                        try:
                            samples.append((float(row[d_key2]), float(row[h_key2])))
                        except:
                            pass
            
            if samples:
                avg_d = sum(s[0] for s in samples) / len(samples)
                avg_h = sum(s[1] for s in samples) / len(samples)
            else:
                avg_d = d_class
                avg_h = float(row.get('height', row.get('树高(m)', 0)))
            
            if avg_h <= 0: continue
            
            v_single = self.calculate_single_volume(row_species, avg_d, avg_h)
            
            count_total = int(row['count_used']) + int(row['count_half']) + int(row['count_fuel'])
            v_row = v_single * count_total
            
            # 原系统按用材树与半用材树的径阶蓄积计算出材；半用材不再折半，薪材只计入蓄积。
            rate = self.get_output_rate(row_species, d_class)
            spec_rate = self.get_spec_rate(row_species, d_class)
            output_volume_base = v_single * (int(row['count_used']) + int(row['count_half']))
            out_row = output_volume_base * rate
            spec_out = output_volume_base * spec_rate
            small_out = output_volume_base * max(0.0, rate - spec_rate)
            
            total_volume_in_plot += v_row
            total_output_in_plot += out_row
            
            results.append({
                **row,
                'avg_d': round(avg_d, 1),
                'avg_h': round(avg_h, 1),
                'v_single': v_single,
                'v_total': round(v_row, 4),
                'output_total': round(out_row, 4),
                'output_rate': rate,
                'spec_output': round(spec_out, 4),
                'small_output': round(small_out, 4),
                'spec_rate': spec_rate,
                '径阶(cm)': d_class,
                '树高(m)': round(avg_h, 1)
            })
            
        scale_factor = (10000.0 / plot_area) * total_area
        vol_per_ha = (total_volume_in_plot / plot_area) * 10000.0
        total_accumulation = vol_per_ha * total_area
        total_output = total_output_in_plot * scale_factor
        
        # 汇总逐径阶规格材/小材
        total_spec = sum(r['spec_output'] for r in results) * scale_factor
        total_small = sum(r['small_output'] for r in results) * scale_factor
        
        # 按树种分组汇总
        species_groups = {}
        species_results = {}
        for r in results:
            sp = r.get('species', '') or r.get('检尺树种', '') or species
            if sp not in species_groups:
                species_groups[sp] = {
                    'species': sp,
                    'total_volume': 0.0, 'total_output': 0.0,
                    'total_spec': 0.0, 'total_small': 0.0,
                    'total_count': 0, 'plot_area': plot_area,
                    'total_area': total_area
                }
                species_results[sp] = []
            species_groups[sp]['total_volume'] += r['v_total']
            species_groups[sp]['total_output'] += r['output_total']
            species_groups[sp]['total_spec'] += r['spec_output']
            species_groups[sp]['total_small'] += r['small_output']
            species_groups[sp]['total_count'] += (int(r.get('count_used', 0)) + int(r.get('count_half', 0)) + int(r.get('count_fuel', 0)))
            species_results[sp].append(r)
        
        # 为每个树种计算缩放后的值
        for sp, g in species_groups.items():
            sp_scale = (10000.0 / plot_area) * total_area
            g['vol_ha'] = round((g['total_volume'] / plot_area) * 10000.0, 2)
            g['total_accumulation'] = round(g['vol_ha'] * total_area, 4)
            g['total_output'] = round(g['total_output'] * sp_scale, 4)
            g['total_spec'] = round(g['total_spec'] * sp_scale, 4)
            g['total_small'] = round(g['total_small'] * sp_scale, 4)
            g['total_trees'] = round(g['total_count'] * (10000.0 / plot_area) * total_area)
            # 平均胸径和树高
            sp_results = species_results[sp]
            valid = [r for r in sp_results if r.get('avg_d', 0) > 0]
            g['avg_d'] = round(sum(r['avg_d'] for r in valid) / len(valid), 1) if valid else 0
            g['avg_h'] = round(sum(r['avg_h'] for r in valid) / len(valid), 1) if valid else 0
        
        summary = {
            'total_volume_in_plot': total_volume_in_plot,
            'vol_per_ha': round(vol_per_ha, 2),
            'total_accumulation': round(total_accumulation, 4),
            'total_output': round(total_output, 4),
            'total_spec': round(total_spec, 4),
            'total_small': round(total_small, 4),
            'total_output_rate': round(total_output / total_accumulation, 4) if total_accumulation > 0 else 0,
            'species_groups': species_groups
        }
        
        return results, summary
