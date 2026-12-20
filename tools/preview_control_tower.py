"""Optional actual-browser QA; run a local server first. No fabricated screenshots.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width':1600,'height':1200}, device_scale_factor=1)
        page.on('pageerror', lambda e:errors.append(str(e)))
        page.goto('http://127.0.0.1:8765', wait_until='networkidle')
        page.wait_for_selector('#citymap rect')
        page.locator('#configuration').select_option('C2')
        page.locator('#algorithm').select_option('alpha_beta')
        page.locator('#reset').click()
        expect(page.locator('#configuration-badge')).to_have_text('C2',timeout=60000)
        page.locator('#risk').check()
        assert page.locator('#citymap rect.cell').count() == 529
        assert page.locator('#fleet-cards .fleet-card').count() == 3
        page.get_by_role('button',name='Step',exact=True).click()
        page.get_by_role('button',name='Run',exact=True).click()
        page.wait_for_timeout(1800)
        page.get_by_role('button',name='Pause',exact=True).click()
        page.wait_for_timeout(800)
        page.locator('#focus').select_option('V0')
        page.locator('#planned').uncheck()
        page.locator('#planned').check()
        assets=ROOT/'docs/assets'
        assets.mkdir(exist_ok=True)
        page.screenshot(path=str(assets/'control-tower-operations.png'),full_page=True)
        page.get_by_role('button',name='Fleet & parcels',exact=False).click()
        assert page.locator('#fleet-table tbody tr').count()==3
        page.get_by_role('button',name='Analytics',exact=False).click()
        page.get_by_role('button',name='Load saved results',exact=True).click()
        expect(page.locator('#historical-search')).to_be_visible()
        assert page.locator('#historical-search tbody tr').count() > 0
        page.get_by_role('button',name='Dispatcher',exact=False).click()
        page.locator('#command').fill('query_risk weather=rain rush_hour=yes')
        page.get_by_role('button',name='Execute',exact=True).click()
        expect(page.locator('#command-result')).to_contain_text('probability_delay')
        page.screenshot(path=str(assets/'control-tower-dispatcher.png'),full_page=True)
        page.get_by_role('button',name='Operations',exact=False).first.click()
        page.set_viewport_size({'width':800,'height':1050})
        page.screenshot(path=str(assets/'control-tower-compact.png'),full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        browser.close()
    assert not errors, errors
    result={'browser':'Microsoft Edge headless','page_errors':errors,'grid_cells':529,'screenshots':3,
            'configuration':'C2','rival':'alpha_beta','risk_overlay':True,
            'group_stamp':'Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)'}
    output=ROOT/'experiments/final/browser_validation.json'
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))


if __name__=='__main__':main()
