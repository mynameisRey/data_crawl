import requests
from bs4 import BeautifulSoup

def to_soup(html_content):
    return BeautifulSoup(html_content, 'html.parser')


def get_cars_id(level_id):
    search_type = 6
    page_index = 1
    page_size = 30
    order_id = 0
    state = 2

    cars_id = []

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
            cars_id.append({
                'series_id': series_id,
                'series_name': series_name,
                'series_img': series_img
            })
        page_index += 1
    return cars_id

if __name__ == '__main__':
    level_id = 101
    cars_id = get_cars_id(level_id)
    print(cars_id)