class CarCover():
    def __init__(self, series_id, series_name, series_img, manufacturer_img, manufacturer, car_price, car_power,
                 average_rating, img_url, config_url):
        self.series_id = series_id
        self.series_name = series_name
        self.series_img = series_img
        self.manufacturer_img = manufacturer_img
        self.manufacturer = manufacturer
        self.car_price = car_price
        self.car_power = car_power
        self.average_rating = average_rating
        self.img_url = img_url
        self.config_url = config_url

    def __str__(self):
        return (
            f"系列ID: {self.series_id}, 系列名称: {self.series_name}, 系列图片: {self.series_img}, 车标: {self.manufacturer_img}, 厂商: {self.manufacturer}"
            f", 价格区间: {self.car_price}, 驱动方式: {self.car_power}, 评分: {self.average_rating}, 图片URL: {self.img_url}, 配置URL: {self.config_url}")
