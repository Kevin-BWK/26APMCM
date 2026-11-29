# -*- coding: utf-8 -*-
"""全工作区一致性核对：文档结构/链接、Q1/Q2/Q3 数字、仓库远端。"""
import base64
import csv
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(r'E:\26亚太\B题正式工作')
REPO = 'Kevin-BWK/26APMCM'
checks = []


def add(name, ok, detail=""):
    checks.append({"check": name, "pass": bool(ok), "detail": str(detail)[:300]})


# 1 目录结构
for sub in ('建模文档', '方案与决策', '验收与核查', '交付说明'):
    add('docs_subdir_' + sub, (ROOT / 'docs' / sub).is_dir())
docs = sorted(p.name for p in (ROOT / 'docs').rglob('*.md'))
add('docs_count', len(docs) >= 14, len(docs))

# 2 本地链接
bad = []
for f in list((ROOT / 'docs').glob('**/*.md')) + [ROOT / 'README.md'] + list((ROOT / 'results').glob('**/*.md')):
    for m in re.finditer(r'\]\(([^)]+)\)', f.read_text(encoding='utf-8')):
        tgt = m.group(1).split('#')[0]
        if tgt.startswith(('http://', 'https://', 'mailto:')):
            continue
        if not (f.parent / tgt).resolve().exists():
            bad.append((str(f.relative_to(ROOT)), tgt))
add('local_links', not bad, bad[:5])

# 3 Q1/Q2 对齐记录
q1a = json.loads((ROOT / 'results/q1/modeling_doc_alignment.json').read_text(encoding='utf-8'))
add('q1_doc_alignment', bool(q1a.get('all_pass')), len(q1a.get('checks', [])))
q2a = json.loads((ROOT / 'results/q2/q2_doc_alignment.json').read_text(encoding='utf-8'))
add('q2_doc_alignment', bool(q2a.get('all_pass')), len(q2a.get('checks', [])))

# 4 Q3 数字与结果文件
core = list(csv.DictReader(open(ROOT / 'results/q3/run1_core/metrics.csv', encoding='utf-8-sig')))


def macro(gas, task, model, dom='cond'):
    v = [float(r['MAE']) for r in core if r['gas'] == gas and r['task'] == task
         and r['model'] == model and r['domain'] == dom]
    return sum(v) / len(v) if v else None


q3p = (ROOT / 'docs/交付说明/Q3_结果页.md').read_text(encoding='utf-8')
ok = (abs(macro('co2', 'H20', 'SUG_mix') - 0.867) < 1e-3
      and abs(macro('co', 'H20', 'SUG_mix') - 1.910) < 1e-3
      and abs(macro('co2', 'Q2', 'SUG_mix') - 0.723) < 1e-3
      and abs(macro('co', 'Q2', 'SUG_mix') - 0.845) < 1e-3)
add('q3_page_numbers', ok, [round(macro('co2', 'H20', 'SUG_mix'), 3), round(macro('co', 'H20', 'SUG_mix'), 3)])

sw = list(csv.DictReader(open(ROOT / 'results/q3/run3_sweep/sweep.csv', encoding='utf-8-sig')))


def swm(gas, H):
    v = [float(r['MAE']) for r in sw if r['gas'] == gas and float(r['H']) == H
         and r['model'] == 'SUG_mix' and r['domain'] == 'cond']
    return sum(v) / len(v) if v else None


add('q3_sweep_numbers', abs(swm('co2', 30.0) - 1.135) < 1e-3 and abs(swm('co', 8.0) - 0.807) < 1e-3,
    [round(swm('co2', 30.0), 3), round(swm('co', 8.0), 3)])

q3doc = (ROOT / 'docs/建模文档/Q3_建模文档.md').read_text(encoding='utf-8')
add('q3_main_model_sug', '主模型为读取已到达烟气的 SUG' in q3doc)
add('q3_su_diagnostic', '诊断对照' in q3doc and 'SU（光谱＋氧耗，不读烟气）' in q3doc)
add('q3_doc_has_sweep', '跨度扫描（SUG 主模型' in q3doc)

# 5 配置版本
q2c = json.loads((ROOT / 'code/q2_config.json').read_text(encoding='utf-8'))
q3c = json.loads((ROOT / 'code/q3_config.json').read_text(encoding='utf-8'))
add('q2_config_version', q2c['config_version'] == 'q2-step1-2026-11-28b', q2c['config_version'])
add('q3_config_version', q3c['config_version'] == 'q3-step0-2026-11-29', q3c['config_version'])

# 6 旧路径残留
stale = ['docs/Q2.md', 'docs/Q1_建模文档.md', 'docs/Q1ex.md', 'results/q1/INDEX.md']
left = []
for f in list((ROOT / 'docs').glob('**/*.md')) + [ROOT / 'README.md']:
    t = f.read_text(encoding='utf-8')
    left += [(str(f.relative_to(ROOT)), s) for s in stale if s in t]
add('no_stale_paths', not left, left[:5])

# 7 远端
def gh(*args):
    return subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')


def remote(path):
    out = gh('api', 'repos/%s/contents/%s' % (REPO, path))
    if out.returncode != 0:
        return None
    return base64.b64decode(json.loads(out.stdout)['content']).decode('utf-8', errors='ignore')


add('remote_q3_doc', remote('docs/建模文档/Q3_建模文档.md') is not None)
add('remote_q3_metrics', remote('results/q3/run1_core/metrics.csv') is not None)
add('remote_q3_sweep', remote('results/q3/run3_sweep/sweep.csv') is not None)
add('remote_q3_page', remote('docs/交付说明/Q3_结果页.md') is not None)
readme = remote('README.md') or ''
add('remote_readme_q3', '主模型已确认改为 **SUG**' in readme and '跨度扫描（SUG）' in readme)
add('remote_readme_no_stale', '待团队确认是否改以 SUG' not in readme)
add('remote_readme_bilingual', '## English Version' in readme)
add('q3_page_fair_control', 'SUG_noSpec' in q3p)
add('q3_doc_fair_control', '光谱特征没有显示稳定增量' in q3doc)
q2doc = (ROOT / 'docs/建模文档/Q2_建模文档.md').read_text(encoding='utf-8')
add('q2_flow_bins', '流量分档描述' in q2doc)
add('remote_readme_fair', 'SUG_noSpec' in readme)

out = {"checks": checks, "all_pass": all(c["pass"] for c in checks)}
(ROOT / 'results/q3/final_consistency.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
for c in checks:
    print("[%s] %-26s %s" % ("PASS" if c["pass"] else "FAIL", c["check"], c["detail"]))
print("\n一致性:", "PASS" if out["all_pass"] else "FAIL")
