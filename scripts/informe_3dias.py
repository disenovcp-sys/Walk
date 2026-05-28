import os, requests, time
from datetime import timezone, timedelta, datetime
from collections import defaultdict

def w_get(url, params, retries=5):
    for i in range(retries):
        try:
            r = requests.get(url, params=params, timeout=120)
            r.raise_for_status()
            return r
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            if i == retries - 1: raise
            time.sleep(30)

BA   = timezone(timedelta(hours=-3))
hoy  = datetime.now(BA).date()
ayer = hoy - timedelta(days=1)

desde = (ayer - timedelta(days=2)).strftime('%Y-%m-%d')
hasta = ayer.strftime('%Y-%m-%d')

K    = os.environ['WINDSOR_KEY']
META = os.environ['META_ACCOUNT']
BOT  = os.environ['TELEGRAM_BOT']
CHAT = os.environ['TELEGRAM_CHAT']

FIELDS = ['ad_name', 'campaign_name', 'spend', 'impressions',
          'actions_offsite_conversion_fb_pixel_purchase',
          'action_values_offsite_conversion_fb_pixel_purchase']

def w(d1, d2):
    p = {'api_key': K, 'account_id': META, 'fields': 'account_id,' + ','.join(FIELDS), 'date_from': d1, 'date_to': d2}
    r = w_get('https://connectors.windsor.ai/facebook', p)
    r.raise_for_status()
    data = r.json()
    rows = data.get('data', data) if isinstance(data, dict) else data
    fil  = [x for x in rows if str(x.get('account_id', META)) == str(META)]
    return fil if fil else rows

rows = w(desde, hasta)

camps = defaultdict(lambda: {'spend': 0.0, 'val': 0.0, 'compras': 0, 'imp': 0})
for row in rows:
    camp = row.get('campaign_name', '') or 'Sin campaña'
    g = float(row.get('spend', 0) or 0)
    if g <= 0: continue
    camps[camp]['spend']   += g
    camps[camp]['val']     += float(row.get('action_values_offsite_conversion_fb_pixel_purchase', 0) or 0)
    camps[camp]['compras'] += int(row.get('actions_offsite_conversion_fb_pixel_purchase', 0) or 0)
    camps[camp]['imp']     += int(row.get('impressions', 0) or 0)

ti = sum(c['spend'] for c in camps.values())
tv = sum(c['val'] for c in camps.values())
tc = sum(c['compras'] for c in camps.values())
roas_total = tv / ti if ti else 0

sem_roas = '\U0001f7e2' if roas_total >= 6 else ('\U0001f7e1' if roas_total >= 3 else '\U0001f534')

desde_f = datetime.strptime(desde, '%Y-%m-%d').strftime('%d/%m')
hasta_f = datetime.strptime(hasta, '%Y-%m-%d').strftime('%d/%m')

lineas = [
    f'\U0001f4ca *CR — Informe 3 días*\n_{desde_f} al {hasta_f}_\n',
    f'\U0001f4b8 Inversión: ${ti:,.0f}',
    f'\U0001f6d2 Compras:   {tc}',
    f'\U0001f4c8 ROAS:      {roas_total:.1f}x {sem_roas}',
    f'\U0001f4b0 CPA:       ${ti/tc:,.0f}' if tc > 0 else '\U0001f4b0 CPA:       —',
    '',
    '*Por campaña:*',
]

for camp, c in sorted(camps.items(), key=lambda x: -x[1]['spend']):
    roas = c['val'] / c['spend'] if c['spend'] else 0
    cpa  = c['spend'] / c['compras'] if c['compras'] else None
    cpm  = c['spend'] / c['imp'] * 1000 if c['imp'] else 0
    sem  = '\U0001f7e2' if roas >= 6 else ('\U0001f7e1' if roas >= 3 else '\U0001f534')
    cpa_str = f'${cpa:,.0f}' if cpa else '—'
    lineas.append(f"• {camp[:40]}\n  ${c['spend']:,.0f} | ROAS {roas:.1f}x {sem} | CPA {cpa_str} | CPM ${cpm:,.0f}")

msg = '\n'.join(lineas)
resp = requests.post(f'https://api.telegram.org/bot{BOT}/sendMessage',
    json={'chat_id': CHAT, 'text': msg, 'parse_mode': 'Markdown'}, timeout=15)
resp.raise_for_status()
print('OK:', resp.json()['result']['message_id'])
