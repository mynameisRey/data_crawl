import hashlib
import time

from sqlalchemy import update

import common
from db.database import session
from entity.qimiao import QI_MIAO

domain = 'https://www.7mjs.com/dmjs/'

cookie = 'PHPSESSID=1o1gpnnr8052jg57hkos30amdp; Hm_lvt_0a977834ddca371197cc832fd2849b93=1716364421; wordpress_logged_in_74f4134518af3e7629e6a899eba5b0b9=mail_29949361%7C1718001461%7Cb069gvKMoPY1Pyu9G3eQs1X7cJUul6lHlmUTBaaZmhM%7C95322fa6a48290eff6ae4a25924d1489423a346bf0e47fc1465834a45b7c956f; Hm_lpvt_0a977834ddca371197cc832fd2849b93='

headers = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
    'Accept-Encoding': 'gzip, deflate, br, zstd',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
    'Cache-Control': 'max-age=0',
    'Origin': 'https://www.7mjs.com',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0',
    'Sec-Ch-Ua': '"Microsoft Edge";v="125", "Chromium";v="125", "Not.A/Brand";v="24"',
    'Sec-Ch-Ua-Mobile': '?0',
    'Sec-Ch-Ua-Platform': '"Windows"',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
    'Sec-Fetch-User': '?1',
    'Upgrade-Insecure-Requests': '1',
    'Host': 'www.7mjs.com',
    'Cookie': 'wordpress_logged_in_74f4134518af3e7629e6a899eba5b0b9=mail_29949361%7C1721009008%7Cdb3ySta7RRsU2lg41g9i6wowpJiMhV9FZGwcVoZGx5Q%7Cece7ea63a6e47cccfd12d663e0d77728b7baf43eedd7893cec0f09bc5bfd61cb'
}


def parse():
    soup = common.to_soup(domain, headers)
    category_ul = soup.find(name='ul', attrs={'class': 'filter'})
    c_li = category_ul.findAll('li')
    category_path_list = []
    print('开始爬取分类...')
    get_category_detail('https://www.7mjs.com/dmjs/', '动漫解说', 1)
    for index, li in enumerate(c_li):
        if index == 0:
            continue
        a = li.find('a')
        category_path = a.get('href')
        category_title = a.find(text=True)
        novel_num = a.find('span').find(text=True)
        c_object = {
            "path": category_path,
            "title": category_title,
            "novel_num": novel_num
        }
        category_path_list.append(c_object)

    print('开始爬取各分类数据..., category_set:{}'.format(category_path_list))
    for index, cp in enumerate(category_path_list):
        category_path = cp['path']
        category = cp['title']
        print('开始爬取分类:\'{}\'下的数据...'.format(category))
        # if index == 0 or index == 1:
        #     continue
        get_category_detail(category_path, category, 1)


def get_category_detail(category_path, category, count):
    try:
        print('页面:{}, 第{}页'.format(category_path, count))
        cp_soup = common.to_soup(category_path, headers)
        # 小说列表
        novel_list = cp_soup.findAll(name='div', attrs={'class': 'col-lg-6 col-12'})
        for n_index, novel in enumerate(novel_list):
            novel_detail_path = novel.find('div', attrs={'class': 'entry-media'}).find('a').get('href')
            qi_miao = get_novel_detail(category, novel_detail_path)
            if qi_miao is None:
                continue
            if session.query(QI_MIAO).filter_by(source_id=qi_miao.source_id).count() == 0:
                session.add(qi_miao)
                session.commit()
                print('成功入库:{}'.format(qi_miao.__dict__))
        # 下一页
        page_component = cp_soup.find(name='div', attrs={'class': 'pagination justify-content-center'})
        next_page = page_component.find(name='a', attrs={'class': 'next'})
    except Exception as e:
        print(f"发生错误：{e}")
        return

    if next_page is not None:
        next_href = next_page.get('href')
        if count > 20:
            return
        count = count + 1
        get_category_detail(next_href, category, count)


def get_novel_detail(category, novel_detail_path):
    novel_soup = common.to_soup(novel_detail_path, headers)
    pay_module = novel_soup.find('div', attrs={'class': 'ripay-content card mb-4'})
    cover_url = novel_soup.find('div', attrs={'class': 'content-area'}).find('div',
                                                                             attrs={'class': 'entry-wrapper'}).find(
        'a').get('href')
    module_p_list = pay_module.findAll('p')
    try:
        if len(module_p_list) > 0:
            novel_download = module_p_list[1]
            novel_video_download = module_p_list[3]
            novel_download_href = novel_download.find('a').get('href')
            novel_video_download_xl = novel_video_download.text
        else:
            module_p_list = pay_module.findAll('div')
            novel_download = module_p_list[2]
            novel_video_download = module_p_list[3].findAll('p')[1]
            novel_download_href = novel_download.find('a').get('href')
            novel_video_download_xl = novel_video_download.text
    except Exception as e:
        print(f"发生错误：{e}")
        return None

    print('novel_href:{}'.format(novel_download_href))
    print('novel_video_迅雷:{}'.format(novel_video_download_xl))
    # 入库
    qi_miao = QI_MIAO()
    qi_miao.source_id = hashlib.md5(novel_detail_path.encode(encoding='UTF-8')).hexdigest()
    qi_miao.source_path = novel_detail_path
    ndp_split = novel_download_href.split('/')
    qi_miao.title = ndp_split[len(ndp_split) - 1].replace('.docx', '')
    qi_miao.category = category
    qi_miao.cover_url = cover_url
    qi_miao.text_url = novel_download_href
    qi_miao.xunlei = novel_video_download_xl
    return qi_miao


def update_cover_url():
    qi_miao_all = session.query(QI_MIAO).filter(QI_MIAO.id > 1541).all()
    session.commit()
    for qi_miao in qi_miao_all:
        r_id = qi_miao.id
        print('r_id:{}'.format(r_id))
        try:
            qm = get_novel_detail(qi_miao.category, qi_miao.source_path)
        except Exception as e:
            print(f"error {e}")
            continue
        cover_url = qm.cover_url
        stmt = update(QI_MIAO).where(QI_MIAO.id == r_id).values(cover_url=cover_url)
        session.execute(stmt)
        session.commit()
        # break


parse()
# qi_miao = get_novel_detail('喜剧剧情', 'https://www.7mjs.com/32251.html')
# update_cover_url()
