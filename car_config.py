import requests
from bs4 import BeautifulSoup
from selenium import webdriver
import time
import re
import mysql.connector

# 用于存储解析或插入失败的 series_id
failed_series_ids = []

def to_soup(url):
    try:
        driver = webdriver.Edge()
        driver.get(url)
        time.sleep(5)  # 缓冲时间，可调
        content = driver.page_source.encode('utf-8')
        driver.close()
        soup = BeautifulSoup(content, "html.parser")
        return soup
    except Exception as e:
        print(f"获取页面内容时发生错误：{e}")
        return None


def get_cars_base(level_id):
    search_type = 6
    page_index = 1
    page_size = 30
    order_id = 0
    state = 2

    cars_base = []

    while True:
        url = f'https://car-web-api.autohome.com.cn/car/search/searchcar?searchtype={search_type}&pageindex={page_index}&pagesize={page_size}&orderid={order_id}&state={state}&levelid={level_id}'
        response = requests.get(url)
        response.raise_for_status()
        more_cars_data = response.json()
        seriesgrouplist_ = more_cars_data.get('result', {}).get('seriesgrouplist', [])
        if not seriesgrouplist_:
            break
        for seriesgrouplist in seriesgrouplist_:
            series_id = seriesgrouplist.get('seriesid')
            series_name = seriesgrouplist.get('seriesname')
            series_img = seriesgrouplist.get('seriesimg')
            cars_base.append({
                'series_id': series_id,
                'series_name': series_name,
                'series_img': series_img
            })
        page_index += 1
    return cars_base


def config_parse(id, url):
    try:
        print("￥")
        config_soup = to_soup(url)
        if not config_soup:
            print("无法获取页面内容")
            failed_series_ids.append(id)  # 记录失败的 series_id
            return {}

        all_div = config_soup.find(name='div', class_='tw-relative')
        cars = all_div.find(name='div', class_='style_table_head__vIWOT')
        cars_config = {}
        count = 0
        car_list = cars.find_all(name='div', class_='style_table_head_spec__3MP1V style_col__kPfGs')
        for spec in car_list:
            count += 1
            name = spec.find(name='a', class_='style_col_spec_name__44m4l').text
            cars_config[name] = []
            print(f'名称: {name}')
        print('---', count)

        # 查找车的基本参数
        nav0 = config_soup.find(id='nav0')
        nav1 = config_soup.find(id='nav1')
        if not nav0 or not nav1:
            print("找不到参数")
            failed_series_ids.append(id)  # 记录失败的 series_id
            return {}

        # 添加 series_id
        for idx, name in enumerate(cars_config.keys()):
            cars_config[name].append(("series_id", id))

        # 获取价格行并添加到参数中
        price_div = config_soup.select('div[class^="style_row__c5h7k"]')[0]
        title = price_div.text.strip()
        # 使用正则表达式提取价格
        price_pattern = re.compile(r'(\d+\.\d+万)')
        prices = price_pattern.findall(title)
        # 将价格添加到对应的车型中
        for idx, name in enumerate(cars_config.keys()):
            if idx < len(prices):
                cars_config[name].append(("厂商指导价", prices[idx]))

        # 获取 nav0 到 nav1 之间的所有 div
        current = nav0.find_next_sibling()
        while current and current != nav1:
            if current and 'style_row__c5h7k' in current.get('class', []):
                details_div = current.find_all('div', class_='style_col__kPfGs')
                title = details_div[0].text.strip()  # 第一个div是标题
                values = [detail_div.text.strip() for detail_div in details_div[1:]]  # 其他div是值
                # 将参数添加到对应的车型中
                for idx_value, value in enumerate(values):
                    car_name = list(cars_config.keys())[idx_value]
                    cars_config[car_name].append((title, value))
            current = current.find_next_sibling()

        for name, info in cars_config.items():
            print(f'{name}:')
            for title, param in info:
                print(f' {title}: {param}')
            print('---')
        return cars_config

    except Exception as e:
        print(f"解析配置时发生错误：{e}")
        failed_series_ids.append(id)  # 记录失败的 series_id
        return {}


def insert_into_db(car_info):
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="123456",
            database="new_energy_vehicle",
            charset="utf8mb4"  # Ensure the connection is using utf8mb4
        )
        cursor = db.cursor()

        insert_car_sql = """ 
        INSERT INTO cars (name, manufacturer, level, energy_type, release_date, guide_price, series_id) 
        VALUES (%s, %s, %s, %s, %s, %s, %s) """
        select_parameters_sql = "SELECT id FROM parameters WHERE name = %s"
        insert_parameters_sql = "INSERT INTO parameters (name) VALUES (%s)"
        insert_car_parameters_sql = "INSERT INTO car_parameters (car_id, parameter_id, value) VALUES (%s, %s, %s)"

        for name, info in car_info.items():
            data = {title: value for title, value in info}
            series_id = data.get('series_id')
            if not series_id:
                print(f"警告：找不到 series_id 对应的值{series_id}，无法插入 {name} 车型数据")
                failed_series_ids.append(data.get('series_id', '未知'))  # 记录失败的 series_id
                continue

            cursor.execute(insert_car_sql, (
                name, data.get("厂商", ""),
                data.get("级别", ""),
                data.get("能源类型", ""),
                data.get("上市时间", ""),
                data.get("厂商指导价", ""),
                series_id
            ))
            car_id = cursor.lastrowid

            for title, value in info:
                if title in ["series_id", "厂商指导价"]:
                    continue
                cursor.execute(select_parameters_sql, (title,))
                parameter_id = cursor.fetchone()
                if parameter_id is None:
                    cursor.execute(insert_parameters_sql, (title,))
                    parameter_id = cursor.lastrowid
                else:
                    parameter_id = parameter_id[0]
                cursor.execute(insert_car_parameters_sql, (car_id, parameter_id, value))

        db.commit()
        cursor.close()
        db.close()

    except Exception as e:
        print(f"数据库操作时发生错误：{e}")
        failed_series_ids.append('数据库插入失败')  # 记录数据库插入失败


if __name__ == '__main__':

    start_time = time.time()  # 开始计时

    # level_ids = [101, 9, 8, 7, 11, 12, 13, 14, 15]
    # for level_id in level_ids:
    #     cars_base = get_cars_base(level_id)
    #     for car in cars_base:
    #         id = car.get('series_id')
    #         series_name = car.get('series_name')
    #         url = f'https://www.autohome.com.cn/config/series/{id}.html#pvareaid=6861421'
    #         if url is None:
    #             print("id为：", id, "，名称为：", series_name, "的配置找不到")
    #         cars_config = config_parse(id, url)
    #         if cars_config:
    #             insert_into_db(cars_config)

    # 失败的 series_id 列表
    # series_ids = [
    #     7692, 6924, 4776, 7344, 5026, 5382, 4904, 6720, 5943, 7577,
    #     5078, 6863, 4554, 5058, 5183, 6895, 7438, 6341, 6950, 7674,
    #     5976, 7741, 7684, 7807, 7673, 6293, 6336, 6898, 7122, 7302,
    #     6975, 6769, 7331, 7337, 7332, 6861, 7394, 6072, 6050, 4240,
    #     7589, 6904, 7508, 6684, 5787, 5322, 4320, 7211, 6641, 7400,
    #     7221, 5861, 6810, 6276, 6677, 7580, 5077, 7726, 7144, 7736,
    #     6675, 7771, 6920, 7447, 7342, 7750, 7263, 5525, 5442, 6274,
    #     7274, 5494, 5289, 7164, 7582, 5420, 7315
    # ]
    #
    # series_ids = [5943, 5058, 6950, 6898, 7394, 4320, 7750, 7164]

    series_ids = [7750, 7164]

    for id in series_ids:
        url = f'https://www.autohome.com.cn/config/series/{id}.html#pvareaid=6861421'
        cars_config = config_parse(id, url)
        if cars_config:
            insert_into_db(cars_config)

    # 打印所有失败的 series_id
    if failed_series_ids:
        print("\n失败的 series_id 列表：")
        for failed_id in failed_series_ids:
            print(failed_id)
    else:
        print("所有车辆配置解析和插入成功。")

    end_time = time.time()  # 结束计时
    elapsed_time = end_time - start_time
    print(f"总耗时: {elapsed_time:.2f} 秒")


