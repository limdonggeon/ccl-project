"""Build an offline HTML report from summary.csv using the standard library."""
import csv
import sys
from html import escape
from pathlib import Path


def render(path):
    path = Path(path)
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    valid = [r for r in rows if r["status"] == "PASS"]
    peak = max([float(r["total_ms"]) for r in valid] + [0.000001])
    html = ['''<!doctype html><html lang="ko"><meta charset="utf-8">
<title>CCL 검증 결과</title><style>
body{font:15px system-ui;color:#183246;margin:4%;background:#f5f7fa}
table{width:100%;background:white;border-collapse:collapse;white-space:nowrap}
td,th{padding:10px;text-align:right;border-bottom:1px solid #dbe4ee}
td:first-child{text-align:left}th{position:sticky;top:0;background:#203e55;color:white}
i{display:block;height:8px;background:#137f77;border-radius:4px}
.cpu{background:#4e74be}.bad{color:#bb2635}p{line-height:1.6}
</style><h1>4방향 CCL 검증 결과</h1>''',
            f'<p>통과 {len(valid)} / {len(rows)} 조건 · check·samples는 1회, bench는 중앙값(ms) · 막대는 전체 시간에 비례</p>',
            '<p>CPU는 순차 실행합니다. simulator 시간은 기능 확인용입니다. '
            '배속은 같은 분할 수의 Python CPU 시간 ÷ hardware 전체 시간입니다.</p>',
            '<table><thead><tr><th>입력</th><th>크기</th><th>분할</th><th>환경</th><th>검증</th>'
            '<th>전체</th><th style="min-width:140px">시간 비교</th><th>준비</th><th>전송 →</th>'
            '<th>실행</th><th>← 회수</th><th>후처리</th><th>배속</th></tr></thead><tbody>']
    for r in rows:
        def fmt(k):
            return f'{float(r[k]):.3f}' if r[k] else '–'
        width = float(r["total_ms"] or 0)*100/peak
        color = 'cpu' if r['backend']=='cpu' else 'dpu'
        cls = 'bad' if r['status']!='PASS' else ''
        cells = [escape(r["suite"] + " / " + r["case"]), r["width"]+"×"+r["height"], r["parts"], escape(r["backend"]),
                 escape(r["status"]), fmt("total_ms"),
                 f'<i class="{color}" style="width:{width:.4f}%"></i>']
        cells += [fmt(k) for k in ("setup_ms","h2d_ms","exec_ms","d2h_ms","post_ms","speedup")]
        html.append(f'<tr class="{cls}"><td>' + '</td><td>'.join(cells) + '</td></tr>')
    html.append('</tbody></table><p>전체 시간에는 버퍼 구성, 결과 디코딩, 자원 해제 등도 포함됩니다.</p></html>')
    (path.parent/"report.html").write_text("\n".join(html), encoding="utf-8")


if __name__ == "__main__":
    render(sys.argv[1])
