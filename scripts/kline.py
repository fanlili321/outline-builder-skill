"""大纲配图取数：指数/基金日K（收盘价），经螺丝钉数据工具箱 /wind/call（走工具箱 Wind 积分池，不扣个人积分）。
替代旧的 live-ppt-tool/live_helpers.kl（那个直接调 wind-mcp-skill CLI，扣个人积分）。接口与返回格式相同：

  import sys, os; sys.path.insert(0, os.path.expanduser('~/.claude/skills/outline-builder/scripts')); import kline
  d = kline.kl('000300.SH', '2020-01-01', '2026-11-30')          # [{'date':'YYYY-MM-DD','close':float}, ...] 升序
  f = kline.kl('510300.SH', '2024-01-01', '2026-11-30', kind='fund')
  s = kline.pct('沪深300', d)                                    # 归一化为相对首日涨跌幅
  w = kline.kl('000300.SH', '2015-01-01', '2026-11-30', freq='W') # 周频=每周最后一个交易日
"""
import datetime as _dt
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dbms_api  # noqa: E402  本技能自带副本，正本在 dbms-toolbox


def _fetch(code, begin, end, kind='index'):
    server, tool = ('fund_data', 'get_fund_kline') if kind == 'fund' else ('index_data', 'get_index_kline')
    res = dbms_api.wind_call(server, tool, {'windcode': code, 'begin_date': begin, 'end_date': end})
    d = res.get('data', res) if isinstance(res, dict) else {}
    if not d or not d.get('columns'):
        return []
    cols = [c['name'] for c in d['columns']]
    i = next(cols.index(n) for n in ('TIME', '_DATE', 'DATE') if n in cols)
    j = cols.index('MATCH')
    out = []
    for row in d['rows']:
        ds = str(row[i])
        ds = ds[:10] if ('-' in ds or 'T' in ds) else f'{ds[:4]}-{ds[4:6]}-{ds[6:8]}'
        try:
            out.append({'date': ds, 'close': float(row[j])})
        except (TypeError, ValueError):
            pass
    return out


def kl(code, start, end, freq='D', kind='index'):
    """start/end: 'YYYY-MM-DD'。按年分段取，空段重试 2 次；freq='W' 时转周频。"""
    y0, y1 = int(start[:4]), int(end[:4])
    seen, out = set(), []
    for y in range(y0, y1 + 1):
        s = start if y == y0 else f'{y}-01-01'
        e = end if y == y1 else f'{y}-12-31'
        seg = _fetch(code, s, e, kind)
        for _ in range(2):
            if seg:
                break
            time.sleep(2)
            seg = _fetch(code, s, e, kind)
        for r in seg:
            if r['date'] not in seen:
                seen.add(r['date']); out.append(r)
    out.sort(key=lambda x: x['date'])
    if str(freq).upper().startswith('W'):
        wk = {}
        for r in out:
            yy, ww, _ = _dt.date.fromisoformat(r['date']).isocalendar()
            wk[(yy, ww)] = r
        out = [wk[k] for k in sorted(wk)]
    return out


def pct(name, data):
    """归一化为相对首日涨跌幅（小数，0.05=5%）。"""
    if not data:
        return {'name': name, 'dates': [], 'values': []}
    base = data[0]['close']
    return {'name': name, 'dates': [x['date'] for x in data], 'values': [x['close'] / base - 1 for x in data]}
