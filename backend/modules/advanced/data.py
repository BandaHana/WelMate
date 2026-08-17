"""模块2: 进阶理财学习 - 模拟博主内容数据"""

POSTS = [
    {
        "id": 1,
        "title": "如何用ROE筛选优质公司?",
        "blogger": "财经林妹妹",
        "platform": "B站",
        "summary": "ROE(净资产收益率)是巴菲特最看重的指标之一。连续5年ROE > 15%的公司，大概率是好公司。",
        "key_points": [
            "ROE = 净利润 / 净资产，反映公司用股东的钱赚了多少钱",
            "> 20% → 极优秀;15%-20% → 良好；< 10% → 一般",
            "要结合负债率看:高ROE + 低负债 才是真优质",
        ],
        "video_url": "https://www.bilibili.com/video/BV1example1",
        "image_desc": "ROE计算公式图解 + 茅台/招商银行ROE对比折线图",
    },
    {
        "id": 2,
        "title": "基金定投的「微笑曲线」策略",
        "blogger": "银行螺丝钉",
        "platform": "微信公众号",
        "summary": "市场下跌时坚持定投，市场上涨时获利了结，形成一条微笑曲线。",
        "key_points": [
            "定投的核心逻辑：低位多买份额，高位少买份额",
            "止盈不止损：设定 20%-30% 的止盈线",
            "选择波动大的指数基金，定投效果更显著",
        ],
        "video_url": "https://www.youtube.com/watch?v=example2",
        "image_desc": "微笑曲线示意图：左侧下跌→底部加仓→右侧上涨→盈利",
    },
    {
        "id": 3,
        "title": "美股 vs A股:散户该买哪个？",
        "blogger": "小Lin说",
        "platform": "YouTube",
        "summary": "两个市场规则不同，散户的优势也不同。关键在于选择适合自己的市场。",
        "key_points": [
            "美股：牛长熊短，适合长期持有；但有汇率风险",
            "A股:牛短熊长，适合波段操作；但更贴近生活",
            "建议：两个市场都配置，分散风险",
        ],
        "video_url": "https://www.youtube.com/watch?v=example3",
        "image_desc": "美股标普500 vs A股沪深300近10年走势对比图",
    },
    {
        "id": 4,
        "title": "散户必看的财报三张表",
        "blogger": "冲浪普拉斯",
        "platform": "B站",
        "summary": "利润表、资产负债表、现金流量表——三张表看懂一家公司。",
        "key_points": [
            "利润表：看公司赚不赚钱（营收、毛利率、净利率）",
            "资产负债表：看公司家底（资产 vs 负债）",
            "现金流量表：看公司\"真金白银\"（经营性现金流最重要）",
        ],
        "video_url": "https://www.bilibili.com/video/BV1example4",
        "image_desc": "三张表核心指标思维导图",
    },
]


def get_all_posts():
    return POSTS
