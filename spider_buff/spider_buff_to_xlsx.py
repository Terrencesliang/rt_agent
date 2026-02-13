import math
import time
from math import inf
from typing import List, Counter

import requests
import tqdm
from bs4 import BeautifulSoup
import pandas as pd
# 导入
import time
from DrissionPage import Chromium
import re


# def get_job_dict():
#     tab = browser.latest_tab
#     dic = {}
#     result = {}
#     tab.get('https://buff.163.com/market/csgo')
#     num = tab.ele('xpath://*[@id="j_market_card"]/div[2]/ul/li[13]/a')
#     tab.wait.load_start()  # 等待页面进入加载状态
#     print(tab.url)
#     return num
#
# if __name__ == '__main__':  # 修正主程序入口
#     browser = Chromium()  # 启动浏览器
#     job_list = ['AK-47']
#
#     # 调用函数时传入必要的参数
#     number = get_job_dict()
#
#     urls = [['https://buff.163.com/market/csgo#game=csgo&page_num={}&tab=selling'.format(num) for num in range(1,number+1)]]
#
#     print(urls)

def countDistinct(n: int) -> int:
    count = 0
    length = len(str(n))  # n的位数

    def has_valid_num(res: int) -> bool:
        """判断是否存在num ≤n，使得num去0后为res"""
        s = str(res)
        # 生成可能的num（在res的数字间插入任意个0，或前后加0）
        # 例如res=12 → 12、102、120、1002、1020、1200...
        # 检查这些num是否有≤n的
        from itertools import product
        digits = list(s)
        slots = len(digits) - 1  # 数字间的缝隙（如12有1个缝隙：1和2之间）
        # 每个缝隙可插入0个或多个0，这里简化为插入0-最大可能个0（避免无限循环）
        max_zeros = len(str(n)) - len(digits)  # 最多插入的0总数
        for zeros in product(range(max_zeros + 1), repeat=slots):
            # 构建num字符串（如digits=[1,2], zeros=[1] → "102"）
            num_str = digits[0]
            for i in range(slots):
                num_str += '0' * zeros[i] + digits[i + 1]
            # 尝试在前后加0（如"012"无效，"120"有效）
            for suffix_zeros in range(max_zeros - sum(zeros) + 1):
                candidate = num_str + '0' * suffix_zeros
                if candidate[0] == '0':
                    continue  # 跳过前导0的情况（num是正整数）
                if int(candidate) <= n:
                    return True
        return False

    # 生成所有可能的res（非0数字组成，位数≤n的位数）
    from itertools import product
    for l in range(1, length + 1):
        # 生成l位非0数字（第一位1-9，其余1-9）
        for digits in product('123456789', repeat=l):
            res = int(''.join(digits))
            if has_valid_num(res):
                count += 1
    return count
# 测试用例
print(countDistinct(10000000))
