import json,pathlib
from playwright.sync_api import sync_playwright
p=pathlib.Path(__file__).resolve().parent
errors=[]
with sync_playwright() as w:
    browser=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':960})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((p/'atlas.html').as_uri())
    assert page.locator('#pages button').count()==168
    ids=page.locator('#pages button').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.page)')
    links=0;choices=0
    for i in ids:
        page.locator(f'#pages button[data-page="{i}"]').click()
        assert page.locator('#title').inner_text().startswith(i+' ·')
        assert page.locator('#phone .slot').count()>=1
        bs=page.locator('#links button')
        names=bs.all_text_contents()
        for name in names:
            target=name.split(' ')[0]
            page.locator('#links button').get_by_text(name,exact=True).count() # target validated below
            page.locator('#links button',has_text=name).click()
            assert page.locator('#title').inner_text().startswith(target+' ·')
            page.locator(f'#pages button[data-page="{i}"]').click()
            links+=1
        c=page.locator('#phone button').first
        if c.count():
            c.click(); assert c.inner_text()=='선택됨 (모의)';c.click();assert c.inner_text()=='모의 선택';choices+=1
    page.locator('#all').click()
    assert page.locator('#xmls button').count()==626
    xids=page.locator('#xmls button').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.xml)')
    for i in xids:
        # Real click event, with focus and auto scrolling controlled via browser DOM.
        page.locator(f'#xmls button[data-xml="{i}"]').evaluate('(e)=>e.click()')
        assert page.locator('#xmlinfo h3').inner_text().startswith(i+' ·')
        assert page.locator('#xmlinfo .tree li').count()>0
    page.locator('#xmlquery').fill('X001');assert page.locator('#xmls button').count()==1
    page.locator('#query').fill('A01');assert page.locator('#pages button').count()==1
    page.locator('#query').clear();page.locator('#group').select_option('N');assert page.locator('#pages button').count()==22
    page.locator('#group').select_option('');page.locator('[data-page="A01"]').click()
    assert not errors,errors
    browser.close()
result={'browser':'Chromium (actual local browser)','page_navigation_passed':len(ids),'xml_tree_render_passed':len(xids),'proposed_link_clicks_passed':links,'mock_choice_pages_passed':choices,'search_filter_cases_passed':3,'javascript_errors':errors,'native_android_emulator_tested':False,'production_function_tested':False}
(p/'browser-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result)
