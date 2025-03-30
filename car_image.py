import concurrent

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
import time
import mysql.connector
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# 用于存储解析或插入失败的 series_id
failed_series_ids = set()
failed_series_ids_lock = threading.Lock()  # 锁定失败ID集合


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
        # 获取页面的颜色信息
        color_soup = to_soup(url)
        if not color_soup:
            print(f"无法获取页面内容: {url}")
            with failed_series_ids_lock:  # 使用锁来保护对集合的写入
                failed_series_ids.add(id)
            return []

        print("count  ", id)

        search_pic_divs = color_soup.find_all('div', class_='search-pic')

        # 标记是否找到按外观分类
        found_color_section = False
        color_info = []

        # 只需要获取一次中控方向盘和车厢座椅的图片
        center = get_center(id, url, "默认")
        seat = get_seat(id, url, "默认")

        # 遍历页面内容查找颜色信息
        for search_pic_div in search_pic_divs:
            left_div = search_pic_div.find('div', class_='search-pic-left')
            text = left_div.text.strip() if left_div else ''

            # 如果找到了按外观分类的部分
            if text == "按外观：":
                found_color_section = True
                print(id, "找到按外观分类")

                right_div = search_pic_div.find('div', class_='search-pic-right')
                color_items = right_div.find_all('li') if right_div else []

                # 处理每种颜色的车身外观和其它细节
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

                # 处理每个颜色的车身外观和其他细节
                for color in color_info:
                    color_url = color['url']
                    appearance = get_appearance(id, color_url, color['name'])
                    other = get_other(id, color_url, color['name'])

                    # 如果获取到的图像信息不完整，记录失败
                    if not (appearance and other):
                        with failed_series_ids_lock:  # 使用锁来保护对集合的写入
                            failed_series_ids.add(id)
                        print(id, f"缺失照片error，颜色：{color['name']}")
                    else:
                        # 将当前颜色的外观和其他细节图像信息添加到 images_info
                        images_info[id].extend(appearance + other)

                # 一旦处理完颜色图像信息，立即将 center 和 seat 添加到 images_info
                images_info[id].extend(center + seat)


        # 如果没有找到按外观分类的部分，添加默认的图片信息
        if not found_color_section:
            print(id, "未找到按外观分类")
            appearance = get_appearance(id, url, "默认")
            other = get_other(id, url, "默认")
            if not (appearance and center and seat and other):
                with failed_series_ids_lock:  # 使用锁来保护对集合的写入
                    failed_series_ids.add(id)
                print(f"{id} error")
            else:
                # 直接添加默认的图片信息到 images_info
                images_info[id].extend(appearance + center + seat + other)

        return color_info
    except Exception as e:
        print(f"解析颜色信息时发生错误（series_id={id}）：{e}")
        with failed_series_ids_lock:  # 使用锁来保护对集合的写入
            failed_series_ids.add(id)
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

        for series_id, images in images_info.items():
            for image in images:
                cursor.execute(insert_image_sql, (
                    series_id, image['name'], image['url'], image['img_type'], image['color']
                ))

        db.commit()
        cursor.close()
        db.close()
    except mysql.connector.Error as e:
        print(f"数据库操作时发生错误：{e}")
    except Exception as e:
        print(f"其他错误：{e}")


def process_car_info(level_id, images_info):
    cars_base = get_cars_base(level_id)
    local_images_info = {}

    for car in cars_base:
        id = car.get('series_id')
        local_images_info[id] = []
        url = f'https://car.autohome.com.cn/pic/series/{id}.html#pvareaid=3454450'
        color_parse(id, url, local_images_info)

    # 合并每个线程的结果
    with threading.Lock():  # 使用锁来合并时的保护
        images_info.update(local_images_info)

    insert_into_db(local_images_info)


def update_levels_in_db(level_id_series_id_map, level_mapping):
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="123456",
            database="new_energy_vehicle"
        )
        cursor = db.cursor()

        non_existing_series_ids = []

        for level_id, series_ids in level_id_series_id_map.items():
            level_value = level_mapping[level_id]
            for series_id in series_ids:
                # 检查 series_id 是否存在
                cursor.execute("SELECT 1 FROM car_images WHERE series_id = %s", (series_id,))
                result = cursor.fetchone()
                if result:
                    # 消费完先前查询的结果
                    cursor.fetchall()
                    # 如果存在，则更新 level 字段
                    cursor.execute("UPDATE car_images SET level = %s WHERE series_id = %s", (level_value, series_id))
                else:
                    # 如果不存在，则添加到 non_existing_series_ids 列表
                    non_existing_series_ids.append(series_id)

        db.commit()
        cursor.close()
        db.close()

        print("不存在的series_id列表：", non_existing_series_ids)

    except Exception as e:
        print(f"数据库操作时发生错误：{e}")

if __name__ == '__main__':
    start_time = time.time()

    level_ids = [101, 9, 8, 7, 11, 12, 13, 14, 15]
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

# if __name__ == '__main__':
#     level_ids = [101, 9, 8, 7, 11, 12, 13, 14, 15]
#     level_mapping = {101: 1, 9: 2, 8: 3, 7: 4, 11: 5, 12: 6, 13: 7, 14: 8, 15: 9}
#     level_id_series_id_map = {}
#
#     # 获取每个 level_id 对应的 series_id 列表
#     for level_id in level_ids:
#         cars_base = get_cars_base(level_id)
#         series_ids = [car['series_id'] for car in cars_base]
#         level_id_series_id_map[level_id] = series_ids
#
#     # 更新数据库中的 level 字段
#     update_levels_in_db(level_id_series_id_map, level_mapping)


# 解析或插入失败的series_id列表： [7852, 7765, 7748, 6808, 7841, 6966, 7912, 7736, 7402, 7856, 6730,
#                                 7783, 5958, 5004, 7377, 7113, 7771, 7794, 7732, 7750, 7151, 7562,
#                                 7363, 7755, 7373, 6501, 7585, 7307, 5825, 7525, 5825, 7455, 7347,
#                                 6953, 6920, 7831, 7524, 6682, 5036, 7294, 2576, 7875, 5939, 5939,
#                                 7613, 7756, 4922, 7517, 5790, 7526, 7830, 5442, 6855, 7596, 6816,
#                                 7914, 7844, 7529, 7770, 7274, 6942, 5420, 7582, 6824, 7627, 5019,
#                                 5992, 7559, 6092, 7315, 6907, 7499, 6315, 5836, 5976, 5976, 5976,
#                                 6002, 2357, 7395, 6293, 6293, 6293, 6427, 6427, 7208, 5046, 5046,
#                                 5046, 5046, 6013, 6013, 4337, 4337, 4337, 4337, 4337, 4337, 7122,
#                                 6035, 6035, 5238, 5238, 4864, 4864, 4609, 4609, 7099, 7099, 5062,
#                                 5062, 7331, 6404, 6404, 6925, 7036, 4942, 4335, 4335, 4335, 4335,
#                                 4335, 4335, 5892, 5892, 5078, 5078, 6543, 4346, 4346, 4346, 4346,
#                                 4346, 4346, 4346, 4346, 7198, 6621, 4421, 6497, 6431, 6462, 6462,
#                                 6462, 6462, 5058, 5058, 5058, 5058, 5953, 5953, 5953, 6714, 5183,
#                                 5403, 7077, 6673, 6341, 6341, 6341, 7048, 7048, 7048, 7048, 6362,
#                                 5189, 6362, 5189, 4614, 6788, 6788, 6488, 6152, 6152, 6152, 6003,
#                                 6003, 6003, 6188, 6188, 6188, 5631, 5631, 5631, 5631, 5904, 4668,
#                                 4668, 4668, 4668, 5865, 5865, 5865, 5865, 6792, 6684, 6684, 6684,
#                                 6684, 6684, 6684, 6684, 6686, 6686, 5787, 5787, 5787, 6208, 6208,
#                                 6500, 6500, 6500, 5520, 5520, 5993, 5993, 5993, 5993, 5993, 6413,
#                                 6413, 6413, 6413, 6413, 6413, 6413, 7119, 7119, 7119, 7119]
#
# 解析或插入失败的series_id列表： [7852, 7765, 7748, 6808, 7841, 7912, 6966, 7402, 7736, 7856, 7783, 6730,
#                                 5004, 5958, 7377, 7113, 7794, 7771, 7750, 7732, 7562, 7151, 7363, 7373,
#                                 7755, 7585, 7525, 7307, 7347, 7455, 6953, 6920, 6501, 5825, 7831, 5825,
#                                 7524, 5036, 6682, 7294, 2576, 7875, 4922, 5790, 7730, 5764, 7442, 5939,
#                                 5939, 7613, 7756, 7517, 7830, 6816, 7914, 7526, 5442, 6855, 7596, 7844,
#                                 7529, 7770, 7582, 7274, 6824, 6942, 7559, 6315, 5836, 5420, 7627, 5019,
#                                 5992, 6092, 7315, 7499, 6907, 5976, 5976, 5976, 6002, 6002, 7807, 7125,
#                                 6161, 7395, 7395, 7395, 7245, 7395, 2357, 6293, 6293, 6293, 6427, 6427,
#                                 7208, 6013, 5046, 5046, 6013, 5046, 5046, 4337, 4337, 4337, 4337, 4337,
#                                 4337, 7122, 5238, 5238, 4864, 4864, 6035, 6035, 4609, 4609, 5062, 5062,
#                                 7099, 7099, 6925, 7331, 6404, 6404, 4335, 4335, 4335, 7036, 4335, 4335,
#                                 4335, 5078, 5078, 4942, 5892, 5892, 6543, 4346, 4346, 4346, 4346, 4346,
#                                 4346, 4346, 4346, 7198, 6621, 4421, 6497, 6431, 6462, 6462, 6462, 6462,
#                                 5058, 5058, 5058, 5058, 5953, 5953, 5953, 5183, 5403, 6714, 7077, 6341,
#                                 6341, 6341, 6673, 5189, 5189, 4614, 7048, 7048, 7048, 7048, 6488, 6362,
#                                 6362, 6788, 6788, 6152, 6152, 6152, 6003, 6003, 6003, 6188, 6188, 6188,
#                                 5631, 5631, 5631, 5631, 4668, 4668, 4668, 4668, 5865, 5865, 5865, 5865,
#                                 6261, 6792, 6792, 6684, 6684, 6684, 6684, 6684, 6684, 6684, 6686, 6686,
#                                 5787, 5787, 5787, 6208, 6208, 6500, 6500, 6500, 5520, 5520, 5993, 5993,
#                                 5993, 5993, 5993, 6413, 6413, 6413, 6413, 6413, 6413, 6413, 7119, 7119,
#                                 7119, 7119]
#
#
#     series_id_set = {
#         4609, 4614, 6152, 2576, 6673, 6682, 6684, 7198, 6686, 7208, 6188, 7732, 7736, 6714, 4668, 5183, 6208, 7748,
#         5189, 7750, 6730, 7755, 7756, 7765, 7770, 7771, 7783, 7274, 7794, 5238, 7294, 6788, 6792, 7307, 7315, 6293,
#         7830, 7831, 6808, 5787, 5790, 6816, 7841, 7331, 7844, 6824, 6315, 7852, 7856, 7347, 5825, 7875, 7363, 6341,
#         6855, 5836, 7373, 7377, 6362, 7395, 7912, 5865, 7402, 7914, 4335, 4337, 4346, 6907, 4864, 6404, 5892, 6920,
#         6925, 6413, 6427, 5403, 6942, 7455, 6431, 6953, 5420, 5939, 2357, 6966, 4922, 6462, 5953, 5442, 4421, 5958,
#         7499, 4942, 5976, 6488, 7517, 6497, 7524, 7525, 7526, 6501, 5992, 7529, 6500, 5993, 6002, 6003, 7036, 6013,
#         7559, 7048, 7562, 5004, 6543, 5520, 6035, 5019, 7582, 7585, 7077, 5036, 7596, 5046, 7099, 7613, 5058, 5062,
#         7113, 7627, 6092, 7119, 7122, 5078, 6621, 7151, 5631
#     }
#
# 不存在的series_id列表： [6497, 6973, 7858, 5889, 4579, 831, 7592, 7399, 7852, 7765, 7748, 6808,
#                         7841, 6966, 7736, 7856, 6730, 5958, 7377, 7113, 7771, 7732, 7151, 7363,
#                         7755, 7307, 7455, 6953, 6920, 7912, 7402, 7783, 5004, 7794, 7750, 7562,
#                         7373, 7585, 7525, 7347, 7831, 7524, 5036, 7294, 7875, 7756, 7613, 7517,
#                         7526, 5442, 6855, 7596, 7844, 7529, 7770, 7274, 6942, 6682, 2576, 4922,
#                         5790, 7830, 6816, 7914, 7582, 6824, 7559, 6315, 5836, 5420, 7627, 5019,
#                         5992, 6092, 7315, 7499]
