import requests
from bs4 import BeautifulSoup
from entity.car_cover import CarCover
import time
import mysql.connector
def to_soup(url):
    # 发送HTTP请求
    response = requests.get(url)
    response.raise_for_status()  # 检查请求是否成功
    # 解析HTML内容
    soup = BeautifulSoup(response.text, 'html.parser')
    return soup


def car_info(url):

    car_detail = []
    try:
        car_soup = to_soup(url)
        car_head = car_soup.find('div', class_='tw-flex tw-items-center tw-flex-wrap tw-h-8 tw-overflow-y-hidden')
        # 厂商图标
        manufacturer_img = "https:" + car_head.find('img')['src']
        car_title = car_head.find('div', class_='tw-ml-1 tw-text-[28px] tw-text-[#111E36] tw-font-semibold').text
        # 厂商
        manufacturer = car_title.split('-')[0]
        # 车名
        car_name = car_title.split('-')[1]
        spans = car_head.find('div', class_='tw-ml-3 tw-text-[14px] tw-text-[#464E64]').findAll('span')
        # 使用列表推导式提取所有span标签的文本内容
        texts = [span.text for span in spans]
        # 使用str.join()方法将所有文本内容拼接成一个字符串
        str = ''.join(texts)

        # 根据 / 分割字符串
        split_car = str.split('/')
        # 去掉第一个元素
        filtered_car = split_car[1:]
        # 将结果拼接成一个字符串
        # 车的驱动方式[纯电/插电]
        car_power = '/'.join(filtered_car)

        # 评分
        rating_div = car_soup.find('div',
                                       class_='tw-ml-1.5 tw-text-[#FF6600] tw-text-[16px] tw-font-bold tw-font-harmony')
        average_rating = rating_div.text.strip() if rating_div else "暂无评分"

        # 厂商指导价
        price_div = car_soup.find('div',
                              class_='tw-w-[230px] tw-relative tw-z-10')
        if price_div:
            car_a = price_div.find('a', class_='tw-shrink-0 tw-ml-3')
            car_price = car_a.text.split('：')[1]
        else:
            car_price = '暂无价格'

        # 汽车图片URL
        img_url = "https://car.autohome.com.cn/pic/series/" + url.split('/')[3] + ".html#pvareaid=3454450"

        car_configs = car_soup.find('div',
                                    class_='tw-ml-6 tw-flex tw-items-center tw-w-[122px] tw-h-[38px] tw-box-border tw-border tw-rounded-sm tw-border-solid tw-bg-gradient-to-b tw-border-[#47D7FF] tw-from-[#DAFCFF] tw-to-[#C8FAFF]/0 hover:tw-from-[#C2F9FF] hover:tw-to-[#C8FAFF]/0')
        # 汽车配置URL
        if car_configs is None:
            config_url = '配置URL未找到'
        else:
            config_url = car_configs.find('a', href=True)['href']

        #print(manufacturer_img, " ", manufacturer, " ", car_name, " ", car_power, " ", car_price, " ", img_url, " ", config_url, " ", average_rating)
        car_detail.append({
            "manufacturer_img": manufacturer_img,
            "manufacturer": manufacturer,
            "car_name": car_name,
            "car_power": car_power,
            "car_price": car_price,
            "average_rating": average_rating,
            "img_url": img_url,
            "config_url": config_url
        })
    except Exception as e:
        print(f"发生错误：{e}")

    return car_detail


def get_cars_base(level_id):
    search_type = 6
    page_index = 1
    page_size = 30
    order_id = 0
    state = 2

    cars_base = []

    while True:

        # 汽车分类URL
        # https://car-web-api.autohome.com.cn/car/search/searchcar?searchtype=6&pageindex=1&pagesize=30&orderid=0&state=2&levelid=101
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

def insert_car(cursor, car):
    insert_sql = """
    INSERT INTO car_cover (series_id, series_name, series_img, manufacturer_img, manufacturer, car_price, car_power, average_rating, img_url, config_url)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
    series_name = VALUES(series_name),
    series_img = VALUES(series_img),
    manufacturer_img = VALUES(manufacturer_img),
    manufacturer = VALUES(manufacturer),
    car_price = VALUES(car_price),
    car_power = VALUES(car_power),
    average_rating = VALUES(average_rating),
    img_url = VALUES(img_url),
    config_url = VALUES(config_url),
    u_time = CURRENT_TIMESTAMP;
    """
    values = (
        car.series_id, car.series_name, car.series_img, car.manufacturer_img, car.manufacturer,
        car.car_price, car.car_power, car.average_rating, car.img_url, car.config_url
    )
    cursor.execute(insert_sql, values)

if __name__ == '__main__':

    start_time = time.time()  # 开始计时

    # 连接数据库
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="123456",
        database="new_energy_vehicle"
    )
    cursor = db.cursor()

    level_ids = [101, 9, 8, 7, 11, 12, 13, 14, 15]
    for level_id in level_ids:
        cars_base = get_cars_base(level_id)
        for car in cars_base:
            id = car.get('series_id')
            # https://www.autohome.com.cn/6962/#pvareaid=6861421
            url = f'https://www.autohome.com.cn/{id}/#pvareaid=6861421'

            series_id = car.get('series_id')
            series_name = car.get('series_name')
            series_img = car.get('series_img')

            car_details = car_info(url)
            for car_detail in car_details:
                manufacturer_img = car_detail.get('manufacturer_img')
                manufacturer = car_detail.get('manufacturer')
                car_name = car_detail.get('car_name')
                car_power = car_detail.get('car_power')
                car_price = car_detail.get('car_price')
                average_rating = car_detail.get('average_rating')
                img_url = car_detail.get('img_url')
                config_url = car_detail.get('config_url')

                car_cover = CarCover(series_id, series_name, series_img, manufacturer_img, manufacturer, car_price, car_power,
                                     average_rating, img_url, config_url)
                insert_car(cursor, car_cover)
                print(car_cover)
                db.commit()
    cursor.close()
    db.close()

    end_time = time.time()  # 结束计时
    elapsed_time = end_time - start_time
    print(f"总耗时: {elapsed_time:.2f} 秒")



    # car_type_urls = ['https://www.autohome.com.cn/price/ev/levelid_101',
    #                  'https://www.autohome.com.cn/price/ev/levelid_9',
    #                  'https://www.autohome.com.cn/price/ev/levelid_8',
    #                  'https://www.autohome.com.cn/price/ev/levelid_7',
    #                  'https://www.autohome.com.cn/price/ev/levelid_11',
    #                  'https://www.autohome.com.cn/price/ev/levelid_12',
    #                  'https://www.autohome.com.cn/price/ev/levelid_13',
    #                  'https://www.autohome.com.cn/price/ev/levelid_14']
    #
    # total = 1
    # for url in car_type_urls:
    #
    #     soup = to_soup(url)
    #
    #     # 找到所有的<li>标签
    #     cars_ul = soup.find('ul',
    #                         class_='tw-grid tw-h-full tw-grid-cols-4 tw-gap-4 tw-pb-8 max-lg:tw-gap-2 xl:tw-grid-cols-5 2xl:tw-grid-cols-6')
    #     car_lis = cars_ul.findAll('li')
    #
    #     i = 1
    #     for item in car_lis:
    #         cover = "https:" + item.find('img')['src']
    #         print(i, "封面：", cover)
    #         info = item.find('div', class_='tw-mt-1 tw-px-4')
    #         car = info.find('a',
    #                         class_='tw-block tw-overflow-hidden tw-text-ellipsis tw-whitespace-nowrap tw-pb-[10px] tw-text-lg tw-font-medium tw-leading-[1] tw-text-[#111E36] hover:tw-text-[#111E36]')
    #         car_name = car.text
    #         car_info_url = "https://www.autohome.com.cn" + car.id('href')
    #
    #         # 获取每台车的信息
    #         car_info(car_info_url)
    #
    #         i = i + 1
    #         print(total, " 执行到 ", car_name)
    #         total = total + 1
    # print("total ", total)
