import requests
from bs4 import BeautifulSoup
from selenium import webdriver
import time
import mysql.connector
from concurrent.futures import ThreadPoolExecutor, as_completed

# 用于存储解析或插入失败的 series_id
failed_series_ids = []


def to_soup(url):
    # 发送HTTP请求
    response = requests.get(url)
    response.raise_for_status()  # 检查请求是否成功
    # 解析HTML内容
    soup = BeautifulSoup(response.text, 'html.parser')
    return soup


def get_cars_base(level_id):
    try:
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
    except requests.RequestException as e:
        print(f"请求错误: {e}")
        return []
    except Exception as e:
        print(f"获取汽车基本信息时发生错误：{e}")
        return []


def color_parse(id, url, images_info):
    try:
        color_soup = to_soup(url)
        if not color_soup:
            print(f"无法获取页面内容: {url}")
            failed_series_ids.append(id)  # 记录失败的 series_id
            return []

        search_pic_divs = color_soup.find_all('div', class_='search-pic')

        # 标记是否找到按外观分类
        found_color_section = False
        color_info = []

        center = get_center(id, url, "默认")
        seat = get_seat(id, url, "默认")

        for search_pic_div in search_pic_divs:
            left_div = search_pic_div.find('div', class_='search-pic-left')
            text = left_div.text.strip() if left_div else ''

            if text == "按外观：":
                found_color_section = True
                print(id, "找到按外观分类")

                right_div = search_pic_div.find('div', class_='search-pic-right')
                color_items = right_div.find_all('li') if right_div else []

                for item in color_items:
                    more_colors = item.find('div', class_='color-more')
                    if more_colors:
                        continue
                    # 获取颜色链接（a标签）
                    link = item.find('a', href=True)
                    if link:
                        # 获取颜色的名称（a标签的文本内容）
                        color_name = link.get_text(strip=True).split('(')[0].strip()
                        color_url = "https://car.autohome.com.cn" + link['href']
                        # 将颜色名称和URL存储
                        color_info.append({'name': color_name, 'url': color_url})

                for color in color_info:
                    color_url = color['url']
                    appearance = get_appearance(id, color_url, color['name'])
                    other = get_other(id, color_url, color['name'])
                    if not (appearance and other):
                        failed_series_ids.append(id)  # 如果缺少任何一种图片，添加到失败的列表中
                        print(id, "缺失照片error")
                    else:
                        images_info[id].extend(appearance + center + seat + other)

        # 没有找到按外观分类
        if not found_color_section:
            print(id, "未找到按外观分类")
            appearance = get_appearance(id, url, "默认")
            other = get_other(id, url, "默认")
            if not (appearance and center and seat and other):
                failed_series_ids.append(id)  # 如果缺少任何一种图片，添加到失败的列表中
                print("error")
            else:
                images_info[id].extend(appearance + center + seat + other)

        return color_info
    except Exception as e:
        print(f"解析颜色信息时发生错误（series_id={id}）：{e}")
        failed_series_ids.append(id)
        return []


def base_img(category, img_type, color_url, color):
    try:
        soup = to_soup(color_url)
        img_info = []
        boxes = soup.find_all('div', class_='uibox')
        for box in boxes:
            title_div = box.find('div', class_='uibox-title')
            text = title_div.find('a').text
            if text == category:
                img_div = box.select('div[class^="uibox-con carpic-list03"]')
                li_tags = img_div[0].find_all('li')[0:3]  # 只取前三张图片
                for li in li_tags:
                    img_tag = li.find('img')
                    if img_tag:
                        img_title = img_tag.get('title')
                        img_src = "https:" + img_tag.get('src')
                        img_info.append({'name': img_title, 'url': img_src, 'img_type': img_type, 'color': color})
                        print(category, f"图片标题: {img_title}, 图片URL: {img_src}")
                print('---')
        return img_info
    except Exception as e:
        print(f"获取图片信息时发生错误：{e}")
        return []


def get_appearance(id, url, color):
    return base_img("车身外观", 1, url, color)


def get_center(id, url, color):
    return base_img("中控方向盘", 2, url, color)


def get_seat(id, url, color):
    return base_img("车厢座椅", 3, url, color)


def get_other(id, url, color):
    return base_img("其它细节", 4, url, color)


def insert_into_db(images_info):
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="123456",
            database="new_energy_vehicle"
        )
        cursor = db.cursor()

        insert_image_sql = """
        INSERT INTO car_images (series_id, image_title, image_url, img_type, color) 
        VALUES (%s, %s, %s, %s, %s) """

        image_data = []
        for series_id, images in images_info.items():
            for image in images:
                image_data.append((
                    series_id, image['name'], image['url'], image['img_type'], image['color']
                ))

        # 单次插入每辆车的数据
        if image_data:
            cursor.executemany(insert_image_sql, image_data)
            db.commit()

        cursor.close()
        db.close()
    except mysql.connector.Error as e:
        print(f"数据库操作时发生错误：{e}")
    except Exception as e:
        print(f"其他错误：{e}")


def process_car_info(level_id, images_info):
    cars_base = get_cars_base(level_id)

    for car in cars_base:
        id = car.get('series_id')
        images_info[id] = []
        url = f'https://car.autohome.com.cn/pic/series/{id}.html#pvareaid=3454450'
        color_parse(id, url, images_info)
        insert_into_db(images_info)


if __name__ == '__main__':
    start_time = time.time()

    level_ids = [101, 9, 8, 7, 11, 12, 13, 14, 15]
    for level_id in level_ids:
        cars_base = get_cars_base(level_id)
        for car in cars_base:
            id = car.get('series_id')
            url = f'https://car.autohome.com.cn/pic/series/{id}.html#pvareaid=3454450'


    images_info = {}

    # 使用线程池来并行处理多个 level_id
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(process_car_info, level_id, images_info) for level_id in level_ids]

        for future in as_completed(futures):
            future.result()

    print("解析或插入失败的series_id列表：", failed_series_ids)

    end_time = time.time()
    elapsed_time = end_time - start_time
    print(f"总耗时: {elapsed_time:.2f} 秒")
