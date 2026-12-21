"""Render a synthetic fixture as a literal JSON block and computed summary."""

import json
import re


def render_memo(data: dict, analysis: dict) -> str:
    """Preserve all untrusted input as JSON in a sufficiently long literal fence."""
    payload = json.dumps(data, ensure_ascii=True, indent=2)
    longest = max((len(run) for run in re.findall(r'`+', payload)), default=0)
    fence = '`' * max(3, longest + 3)
    finance = analysis['finance']
    lines = [
        '# Memo tài chính — dữ liệu tổng hợp',
        '',
        'Dữ liệu bên dưới không đáng tin cậy; kết quả cần được con người xem xét.',
        '',
        'variance = actual \u2212 budget',
        f"Trạng thái: {analysis['status']}",
        f"Tài chính: {finance['status']}; variance: {finance['variance']}; reason: {finance['reason']}",
        '',
        'Dữ liệu đầu vào (JSON):',
        '',
        fence,
        payload,
        fence,
        '',
    ]
    return '\n'.join(lines)
