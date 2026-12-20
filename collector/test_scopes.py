"""Offline routing test for the collector dashboard and scheduled job."""
import sys, tempfile
from pathlib import Path
from unittest.mock import patch
import desktop as ui
import collect

def test_scopes():
    root=ui.tk.Tk()
    root.withdraw()
    try:
        app=ui.Dashboard(root)
        for scope,button in app.scan_buttons.items():
            with patch.object(ui.subprocess,'Popen') as launch:
                button.invoke()
                assert launch.call_args.args[0][-2:]==['--scope',scope]
                app.process=None
            app.refresh()
    finally:
        root.destroy()
    with tempfile.TemporaryDirectory() as folder:
        for scope in [None,'Municipality','Federal','All']:
            args=['collect.py','--state',folder]+(['--scope',scope] if scope else [])
            expected={k for k,s in collect.SITES.items() if scope in (None,'All',s['level'])}
            with patch.object(sys,'argv',args), patch.object(collect,'read_listing') as fetch, patch.object(collect,'parse',return_value=[]):
                assert collect.main(lambda rows: None)==0
                assert {c.args[0] for c in fetch.call_args_list}==expected
            assert not collect.selected_sources(scope or 'All',expected)
    print('Dashboard, scheduled default, scan routing and exclusions passed')

if __name__=='__main__':test_scopes()
