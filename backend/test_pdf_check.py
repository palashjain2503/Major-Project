import io,sys
sys.path.insert(0, '.')
from app.reports import build_sleep_report_pdf
r = {
    'generated_at':'2026-09-06 10:00',
    'file_name':'test.edf',
    'channel':'EEG Fz',
    'sampling_rate':100,
    'epoch_seconds':30,
    'sleep_score':85,
    'sleep_category':'Good',
    'stage_percentages':{'Wake':5,'N1':5,'N2':60,'N3':20,'REM':10},
    'deviations':{},
    'analysis_minutes':120.0,
    'total_minutes':120.0,
    'targets':{'Wake':(0,10),'N1':(0,5),'N2':(45,60),'N3':(10,20),'REM':(15,25)},
    'stage_order':['Wake','N1','N2','N3','REM']
}
try:
    b = build_sleep_report_pdf(r)
    print('OK', isinstance(b, io.BytesIO))
    with open('backend/test_report.pdf','wb') as f:
        f.write(b.getvalue())
    print('wrote backend/test_report.pdf')
except Exception as e:
    print('ERROR', e)
    raise
