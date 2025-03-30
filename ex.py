import mysql.connector
from mysql.connector import Error

# 数据库连接配置
config = {
    'user': 'roor',
    'password': '123456',
    'host': 'localhost',
    'database': 'new_energy_vehicle',
    'raise_on_warnings': True
}

# 创建连接
try:
    # 连接数据库
    connection = mysql.connector.connect(
        host="localhost",
        user="root",
        password="123456",
        database="new_energy_vehicle"
    )
    # 创建游标
    cursor = connection.cursor()

    # 创建表（如果表不存在）
    create_cars_table_query = """
        CREATE TABLE IF NOT EXISTS cars (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255),
            manufacturer VARCHAR(255),
            level VARCHAR(255),
            energy_type VARCHAR(255),
            release_date VARCHAR(255)
        );
        """

    create_parameters_table_query = """
        CREATE TABLE IF NOT EXISTS parameters (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) UNIQUE
        );
        """

    create_car_parameters_table_query = """
        CREATE TABLE IF NOT EXISTS car_parameters (
            id INT AUTO_INCREMENT PRIMARY KEY,
            car_id INT,
            parameter_id INT,
            value VARCHAR(255),
            FOREIGN KEY (car_id) REFERENCES cars(id),
            FOREIGN KEY (parameter_id) REFERENCES parameters(id)
        );
        """

    cursor.execute(create_cars_table_query)
    cursor.execute(create_parameters_table_query)
    cursor.execute(create_car_parameters_table_query)

    # 示例数据
    data = {
        "小米SU7 2024款 700km 后驱长续航智驾版": {
            "厂商": "小米汽车",
            "级别": "中大型车",
            "能源类型": "纯电动",
            "上市时间": "2024.03",
            "CLTC纯电续航里程(km)": "700",
            "电池快充时间(小时)": "0.42",
            "电池快充电量范围(%)": "10-80",
            "最大功率(kW)": "220",
            "最大扭矩(N·m)": "400",
            "车身结构": "4门5座三厢车",
            "电动机(Ps)": "299",
            "长*宽*高(mm)": "4997*1963*1455",
            "官方0-100km/h加速(s)": "5.28",
            "最高车速(km/h)": "210",
            "电能当量燃料消耗量(L/100km)": "1.39",
            "整车质保": "五年或10万公里",
            "整备质量(kg)": "1980",
            "最大满载质量(kg)": "2430"
        },
        # 其他车型数据...
    }

    # 插入数据
    for name, params in data.items():
        insert_car_query = """
            INSERT INTO cars (name, manufacturer, level, energy_type, release_date)
            VALUES (%s, %s, %s, %s, %s);
            """
        car_values = (name, params["厂商"], params["级别"], params["能源类型"], params["上市时间"])
        cursor.execute(insert_car_query, car_values)
        car_id = cursor.lastrowid

        for param_name, param_value in params.items():
            if param_name not in ["厂商", "级别", "能源类型", "上市时间"]:
                insert_parameter_query = """
                    INSERT INTO parameters (name)
                    SELECT * FROM (SELECT %s) AS tmp
                    WHERE NOT EXISTS (
                        SELECT name FROM parameters WHERE name = %s
                    ) LIMIT 1;
                    """
                cursor.execute(insert_parameter_query, (param_name, param_name))

                get_parameter_id_query = """
                    SELECT id FROM parameters WHERE name = %s;
                    """
                cursor.execute(get_parameter_id_query, (param_name,))
                parameter_id = cursor.fetchone()[0]

                insert_car_parameter_query = """
                    INSERT INTO car_parameters (car_id, parameter_id, value)
                    VALUES (%s, %s, %s);
                    """
                car_parameter_values = (car_id, parameter_id, param_value)
                cursor.execute(insert_car_parameter_query, car_parameter_values)

    # 提交事务
    connection.commit()
    print("Data inserted successfully.")
except Error as e:
    print(f"Error: {e}")
finally:
    if connection.is_connected():
        cursor.close()
        connection.close()
        print("MySQL connection is closed.")
