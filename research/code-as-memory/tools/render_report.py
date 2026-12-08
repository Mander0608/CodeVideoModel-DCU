"""Render the dated Markdown report as a standalone styled HTML file (stdlib)."""
from pathlib import Path
import html
import re

def inline(text):
    text = html.escape(text)
    text = re.sub(r'\[([^\]]+)\]\(([^\s)]+)\)', r'<a href="\2">\1</a>', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    return re.sub(r'`([^`]+)`', r'<code>\1</code>', text)

def render(text):
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([x.strip() for x in lines[i].strip('|').split('|')])
                i += 1
            out.append('<div class="table-wrap"><table><thead><tr>'+''.join('<th>'+inline(x)+'</th>' for x in rows[0])+'</tr></thead><tbody>')
            for row in rows[2:]:
                out.append('<tr>'+''.join('<td>'+inline(x)+'</td>' for x in row)+'</tr>')
            out.append('</tbody></table></div>')
            continue
        match = re.match(r'^(#{1,3}) (.+)', line)
        if match:
            level = len(match[1])
            out.append(f'<h{level}>{inline(match[2])}</h{level}>')
        elif line.startswith('> '):
            out.append('<blockquote>'+inline(line[2:])+'</blockquote>')
        else:
            out.append('<p>'+inline(line)+'</p>')
        i += 1
    return '\n'.join(out)

def main():
    root = Path(__file__).resolve().parents[3]
    source = root / 'docs/PROGRESS_REPORT_20261208_ZH.md'
    target = source.with_suffix('.html')
    css = '''body{margin:0;background:#eef1f4;color:#20262e;font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif;line-height:1.85}main{max-width:1040px;margin:36px auto;background:white;padding:52px 60px;box-shadow:0 8px 36px #15233412}h1{font-size:30px;line-height:1.45;margin-top:0}h2{font-size:23px;margin-top:42px;border-bottom:1px solid #dce3eb;padding-bottom:8px}h3{font-size:18px;margin-top:28px}p{font-size:15px}a{color:#185e9d;text-decoration:none}a:hover{text-decoration:underline}table{border-collapse:collapse;width:100%;font-size:13px;line-height:1.7}th,td{border:1px solid #d8dfe7;padding:11px 13px;text-align:left;vertical-align:top}th{background:#eaf0f7;color:#213952}tr:nth-child(even){background:#f8fafc}.table-wrap{overflow:auto;margin:22px 0}blockquote{margin:24px 0;padding:0 20px;border-left:3px solid #7797b8;color:#374859}code{background:#f2f4f7;padding:2px 4px;overflow-wrap:anywhere}.meta{font-size:12px;color:#64748b;letter-spacing:1px}footer{margin-top:40px;padding-top:18px;border-top:1px solid #dce3eb;color:#64748b;font-size:12px}@media(max-width:760px){main{margin:0;padding:28px 20px}h1{font-size:25px}}@media print{body{background:white}main{box-shadow:none;margin:0;padding:0}h2,h3{break-after:avoid}tr{break-inside:avoid}thead{display:table-header-group}a{color:inherit}}'''
    target.write_text('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Code as Memory 阶段进展报告</title><style>'+css+'</style></head><body><main><div class="meta">RESEARCH PROGRESS · 2026-12-08</div>'+render(source.read_text(encoding='utf-8'))+'<footer>CodeVideoModel-DCU · 阶段进展与证据归档 · 可通过浏览器打印为 PDF</footer></main></body></html>',encoding='utf-8',newline='\n')
    print(target)

if __name__ == '__main__':
    main()
