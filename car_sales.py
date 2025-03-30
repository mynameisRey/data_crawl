import requests
from bs4 import BeautifulSoup
from selenium import webdriver
import time
import re
import mysql.connector
from datetime import datetime


def to_soup(url):
    try:
        driver = webdriver.Edge()
        driver.get(url)
        time.sleep(2)  # 缓冲时间，可调
        content = driver.page_source.encode('utf-8')
        driver.close()
        soup = BeautifulSoup(content, "html.parser")
        return soup
    except Exception as e:
        print(f"获取页面内容时发生错误：{e}")
        return None


def sales_parse(url, month):
    try:
        print("开始")
        soup = to_soup(url)
        if not soup:
            print("无法获取页面内容")
            return None

        car_sales = []
        # 查找所有包含 data-rank-num 属性的 div 元素
        ranked_divs = soup.find_all('div', attrs={'data-rank-num': True}, limit=50)
        for div in ranked_divs:

            rank_change = 0
            sales = 0

            #获取车型排行
            ranking = div['data-rank-num']

            #获取车型名称
            series_name = div.find(name='div', class_='tw-text-nowrap tw-text-lg tw-font-medium hover:tw-text-[#ff6600]').text

            #获取排名变化（相比上个月）
            # 查找排名变化的div元素（上升）
            rank_change_div_plus = div.find(
                name='div',
                class_='tw-mt-[5px] tw-flex tw-min-w-[50px] tw-items-center tw-justify-center tw-text-[15px] tw-font-[600] tw-leading-[21px] tw-text-[#FF6600]'
            )
            # 查找排名变化的div元素（下降）
            rank_change_div_minus = div.find(
                name='div',
                class_='tw-mt-[5px] tw-flex tw-min-w-[50px] tw-items-center tw-justify-center tw-text-[15px] tw-font-[600] tw-leading-[21px] tw-text-[#1CCD99]'
            )
            if rank_change_div_plus:
                rank_change_text = rank_change_div_plus.get_text(strip=True)
                rank_change = int(rank_change_text) if rank_change_text.lstrip('+-').isdigit() else 0
            elif rank_change_div_minus:
                rank_change_text = rank_change_div_minus.get_text(strip=True)
                rank_change = -int(rank_change_text) if rank_change_text.lstrip('+-').isdigit() else 0

            #获取车型销量
            sales_div = div.find(name='div', class_='tw-mb-0.5 tw-flex tw-items-center')
            sales = sales_div.find(name='span', class_='tw-pt-[5px] tw-text-[22px] tw-font-[500] tw-leading-none').text

            print(f"series_name {series_name} rank {ranking} rank_change {rank_change} sales {sales} month {month}")

            # 将销量月份字符串转换为日期对象
            sales_month = datetime.strptime(month, '%Y-%m').date()
            # 添加到car_sales列表
            car_sales.append({
                'series_name': series_name,
                'ranking': ranking,
                'rank_change': rank_change,
                'sales': sales,
                'sales_month': sales_month
            })

        return car_sales
    except Exception as e:
        print(f"解析配置时发生错误：{e}")
        return None


# 用于存储解析或插入失败的 series_id
failed_series_ids = []


def insert_into_db(car_sales):
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="123456",
            database="new_energy_vehicle",
            charset="utf8mb4"  # Ensure the connection is using utf8mb4
        )
        cursor = db.cursor()

        insert_query = """
                INSERT INTO car_sales (series_name, ranking, rank_change, sales, sales_month)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                ranking = VALUES(ranking),
                rank_change = VALUES(rank_change),
                sales = VALUES(sales)
                """

        for car_sale in car_sales:
            values = (
                car_sale['series_name'],
                car_sale['ranking'],
                car_sale['rank_change'],
                car_sale['sales'],
                car_sale['sales_month']
            )
            cursor.execute(insert_query, values)

        db.commit()
        cursor.close()
        db.close()

    except Exception as e:
        print(f"数据库操作时发生错误：{e}")
        failed_series_ids.append('数据库插入失败')  # 记录数据库插入失败


if __name__ == "__main__":

    start_time = time.time()  # 开始计时


    sales_months = ['2024-12', '2025-01', '2025-02']
    for month in sales_months:
        url = f'https://www.autohome.com.cn/rank/9-2305-0-0_9000-x-x-x/{month}.html'
        car_sales = sales_parse(url, month)
        insert_into_db(car_sales)

