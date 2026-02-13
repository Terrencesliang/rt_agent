import time

import requests
import tqdm
from bs4 import BeautifulSoup
import pandas as pd
# 导入
import time
from DrissionPage import Chromium
import re

def get_job_dict():
    tab = browser.latest_tab
    dic = {}
    for job in job_list:
        tab.get('https://www.zhaopin.com/sou/jl765/kw/p1?kt=3')
        inp = tab.ele('xpath://*[@id="filter-hook"]/div/div[1]/div/div[1]/input')
        time.sleep(1)
        inp.clear(by_js=True)
        inp.input(job)
        time.sleep(1)
        tab.ele('xpath://*[@id="filter-hook"]/div/div[1]/div/button').click()
        tab.wait.load_start()  # 等待页面进入加载状态
        print(tab.url)

        kwd = re.findall('kw(.*?)/p1\?', str(tab.url))
        print(kwd)
        # time.sleep(1)
        dic[job] = kwd
    print(dic)
    return dic







if __name__ == '__main__':
    # 连接浏览器
    browser = Chromium()
    # 获取标签页对象

    job_list = [
        "Java开发"]
    jobs = get_job_dict()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:100.0) Gecko/20100101 Firefox/100.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Connection": "keep-alive"
    }
    pages = 50
    urls = [['https://www.zhaopin.com/sou/jl765/kw{}/p{}?kt=3'.format(item[0], page) for page in range(1, pages + 1)] for item in list(jobs.values()) if len(item)]
    print(urls)
    # urls = sum(urls, [])
    # results = []
    # print(urls)
    # for url in tqdm.tqdm(urls):
    #     try:
    #         res = requests.get(url, headers=headers)
    #
    #         soup = BeautifulSoup(res.text, 'lxml')
    #         job_list = soup.find_all('div', class_='joblist-box__item clearfix joblist-box__item-unlogin')
    #         for job in job_list:
    #             try:
    #                 jobinfo_name = job.find('a', class_='jobinfo__name').text.replace('\n', '').strip()
    #                 link = job.find('a', class_='jobinfo__name')['href']
    #
    #                 salary = job.find('p', class_='jobinfo__salary').text.replace('\n', '').strip()
    #                 tag = job.find_all('div', class_='joblist-box__item-tag')
    #                 tag = [item.text.replace('\n', '').strip() for item in tag]
    #                 tag = "|".join(tag)
    #                 other_info = job.find_all('div', class_='jobinfo__other-info-item')
    #                 location = other_info[0].text.replace('\n', '').strip()
    #                 exp = other_info[1].text.replace('\n', '').strip()
    #                 edu = other_info[2].text.replace('\n', '').strip()
    #                 company_name = job.find('a', class_='companyinfo__name').text.replace('\n', '')
    #                 print(
    #                     jobinfo_name, company_name, salary, tag, location, exp, edu, link
    #                 )
    #                 results.append([
    #                     jobinfo_name, company_name, salary, tag, location, exp, edu, link
    #                 ])
    #             except Exception as e:
    #                 print(e)
    #     except Exception as page_err:
    #         print('page err', page_err)
    #
    #     time.sleep(1)
    # print(results)
    # df = pd.DataFrame(results)
    # df.to_csv('zhilian.csv', encoding='utf_8_sig', index=False)