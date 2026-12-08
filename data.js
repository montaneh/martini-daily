window.MARTINI_DAILY_DATA = {
  site: {
    title: "马天尼DAILY",
    updatedAt: "2026-12-08",
    timezone: "Asia/Shanghai",
    editorialMode: "manual"
  },
  categories: [
    { id: "emerging-tech", name: "新兴科技", short: "TECH" },
    { id: "brain-cognition", name: "脑认知科学", short: "MIND", topics: ["研究资讯", "书籍推荐"] },
    { id: "music-tech", name: "音乐科技与乐器", short: "SOUND" },
    { id: "fashion-art", name: "时尚与艺术品", short: "FORM" },
    { id: "yoga-science", name: "瑜伽", short: "YOGA", topics: ["科学", "商业", "哲学"] }
  ],
  issues: [
    { date: "2026-12-08", number: "001", note: "今日策展" },
    { date: "2026-12-07", number: "002", note: "前沿交叉" },
    { date: "2026-12-06", number: "003", note: "研究档案" }
  ],
  articles: [
    {
      id: "gemini-robotics-er-16",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/7/7a/BD_Spot_Milan_2022.jpg",
        alt: "Google DeepMind 发布页提到的波士顿动力 Spot 四足机器人",
        credit: "Saggittarius A · Spot 设备资料照（2022）· CC BY-SA 4.0",
        page: "https://commons.wikimedia.org/wiki/File:BD_Spot_Milan_2022.jpg",
        license: "https://creativecommons.org/licenses/by-sa/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "emerging-tech",
      title: "Gemini Robotics-ER 1.6：让机器人读懂仪表与多视角现场",
      summary: "Google DeepMind 发布面向实体机器人的推理模型更新，重点增强空间指向、多视角成功判断与工业仪表读取。它是官方产品与研究动态，而非独立同行评审结论；页面同时公开了任务示例、基准图与安全评估。",
      source: "Google DeepMind",
      sourceType: "官方研究机构",
      publishedAt: "2026-04-14",
      evidence: "官方发布",
      peerReviewed: false,
      url: "https://deepmind.google/blog/gemini-robotics-er-1-6/",
      tags: ["AI", "机器人", "具身智能", "智能硬件"]
    },
    {
      id: "neural-information-formatting",
      image: {
        license: "https://creativecommons.org/licenses/by-nc-nd/4.0/",
        display: "contain",
        src: "https://media.springernature.com/m685/springer-static/image/art%3A10.1038%2Fs41593-026-02514-7/MediaObjects/41593_2026_2514_Fig1_HTML.png",
        alt: "论文图 1：神经群体信息编码研究",
        credit: "Ruff 等 / Nature Neuroscience · 图 1"
      },
      issueDate: "2026-12-08",
      category: "brain-cognition",
      title: "不同脑区可能以不同“格式”编码同一类信息",
      topic: "研究资讯",
      summary: "研究比较视觉运动区 MT 与背外侧前额叶的群体神经活动，提出脑区差异不只在“编码什么”，还在于如何组织和格式化信息。这为理解感觉、决策与奖励计算之间的分工提供了新的分析框架。",
      source: "Nature Neuroscience",
      sourceType: "学术期刊",
      publishedAt: "2026-11-10",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://www.nature.com/articles/s41593-026-02514-7",
      tags: ["神经编码", "前额叶", "视觉", "决策"]
    },
    {
      id: "gum-general-midi",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/9XFQQoIjCyY",
        alt: "The Crow Hill Company 的 GUM 发布演示",
        credit: "The Crow Hill Company · GUM 官方演示",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "music-tech",
      title: "GUM 用 128 件虚拟乐器重新想象 General MIDI",
      summary: "Crow Hill 推出的 GUM 把经典 General MIDI 的 128 音色结构做成现代插件，并提供免费与付费版本。它更像一次标准化音色库的当代复兴：既保留熟悉的乐器映射，也加入多采样、动态层与逐月扩展。",
      source: "MusicRadar",
      sourceType: "专业媒体",
      publishedAt: "2026-12-02",
      evidence: "编辑报道",
      peerReviewed: false,
      url: "https://www.musicradar.com/music-tech/with-128-instruments-in-one-free-plugin-gum-is-bringing-general-midi-back-from-the-dead",
      tags: ["虚拟乐器", "插件", "General MIDI", "声音设计"]
    },
    {
      id: "moma-malvestir",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/2/25/Willy_Chavarria.jpg",
        alt: "Malvestir 参展设计师 Willy Chavarria 的肖像",
        credit: "Steven Biccard · 参展设计师 Willy Chavarria 肖像 · CC BY-SA 4.0",
        page: "https://commons.wikimedia.org/wiki/File:Willy_Chavarria.jpg",
        license: "https://creativecommons.org/licenses/by-sa/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "fashion-art",
      title: "Malvestir：用时尚语言挑战身份的商品化",
      summary: "MoMA PS1 公布 2027 年展览 Malvestir，汇集来自美洲的二十位艺术家与设计师，以服装、摄影、绘画、雕塑、影像和纺织构成跨媒介对话，讨论品味、劳动、身体政治与身份。",
      source: "MoMA PS1",
      sourceType: "美术馆官方",
      publishedAt: "2026-11-19",
      evidence: "官方公告",
      peerReviewed: false,
      url: "https://press.moma.org/exhibition/malvestir/",
      tags: ["时尚", "当代艺术", "身份", "纺织"]
    },
    {
      id: "yoga-emotional-wellbeing-review",
      image: {
        src: "https://www.frontiersin.org/files/Articles/100258/xml-images/fnhum-08-00770-g001.webp",
        alt: "综述作者 Crystal L. Park 参与的另一篇论文所提出的瑜伽调节理论图",
        credit: "Gard、Noggle、Park、Vago 与 Wilson · 相关理论图（2014）· CC BY 4.0",
        page: "https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2014.00770/full#F1",
        license: "https://creativecommons.org/licenses/by/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "yoga-science",
      topic: "科学",
      title: "瑜伽对躯体疾病患者情绪福祉的证据仍然不一致",
      summary: "系统综述纳入 17 项研究：与等待名单或常规治疗相比，部分研究观察到改善；但面对积极对照时，瑜伽的额外优势明显减少。结论强调研究质量与结局定义差异，尚不足以把效应概括为普遍确定。",
      source: "Journal of Health Psychology / PubMed",
      sourceType: "系统综述",
      publishedAt: "2026-11-19",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://pubmed.ncbi.nlm.nih.gov/43055196/",
      tags: ["瑜伽", "情绪福祉", "系统综述", "证据质量"]
    },
    {
      id: "a16z-ai-writing-podcast",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/2q3hhDDmgpQ",
        alt: "The a16z Show 本集官方视频封面",
        credit: "The a16z Show · 官方节目封面",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "emerging-tech",
      title: "识别 AI 写作为什么容易误判？",
      summary: "Pangram 联合创始人 Max Spero 解释检测工具如何综合全文的弱信号，以及训练数据污染如何影响判断。学校和出版机构需要怎样权衡误判的代价，是这集最值得听的部分。a16z 是 Pangram 的投资方。",
      source: "The a16z Show",
      sourceType: "播客",
      publishedAt: "2026-12-03",
      evidence: "播客 · 投资方访谈",
      peerReviewed: false,
      url: "https://a16z.com/podcast/why-chatgpt-and-claude-still-dont-write-like-humans/",
      supportingSource: {
        label: "a16z 投资披露",
        url: "https://a16z.com/announcement/investing-in-pangram/"
      },
      podcast: {
        participants: "Olivia Moore 对谈 Max Spero",
        duration: "51 分钟",
        listenUrl: "https://player.simplecast.com/f3af5f95-e6a7-464a-b42f-2d50daf046ff?color=F0ECE3&dark=false"
      },
      tags: ["播客", "AI 写作", "训练数据", "误判"]
    },
    {
      id: "brain-inspired-computation-podcast",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/bD-GJkbNnBw",
        alt: "Brain Inspired 第 251 集官方视频封面",
        credit: "Brain Inspired · 官方节目封面",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "brain-cognition",
      topic: "研究资讯",
      title: "大脑是计算机器吗？三位研究者的交锋",
      summary: "两位神经科学家和一位科学哲学家讨论「计算」能否解释从感知到情绪的脑活动。听三人如何定义计算，也就能理解为什么他们会提出不同的研究问题。",
      source: "Brain Inspired #251",
      sourceType: "播客",
      publishedAt: "2026-12-02",
      evidence: "播客 · 研究者对谈",
      peerReviewed: false,
      url: "https://braininspired.co/podcast/251/",
      supportingSource: {
        label: "节目文字稿",
        url: "https://www.thetransmitter.org/brain-inspired/brains-arent-computational-machines-so-what-are-they/"
      },
      podcast: {
        participants: "Paul Middlebrooks 对谈 Luiz Pessoa、Xaq Pitkow 与 Luis Favela",
        duration: "88 分钟",
        listenUrl: "https://www.youtube.com/watch?v=bD-GJkbNnBw"
      },
      tags: ["播客", "计算神经科学", "科学哲学", "感知", "情绪"]
    },
    {
      id: "sound-on-sound-wavetable-podcast",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/kRe9hGWqdMM",
        alt: "Sound On Sound 波表合成单集的官方视频封面",
        credit: "Sound On Sound · 官方视频封面",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "music-tech",
      title: "波表合成怎么用单周期波形做出动态音色？",
      summary: "合成器工程师 Bob Coover 和作曲人 Anthony Marinelli 解释音色如何在多个单周期波形之间渐变。可以从音频 11:08 听波形渐变，或跳到 30:05 听如何用实体控件做音色变化。",
      source: "Sound On Sound Electronic Music",
      sourceType: "播客",
      publishedAt: "2026-09-04",
      evidence: "播客 · 长听",
      peerReviewed: false,
      url: "https://www.soundonsound.com/techniques/wavetable-synthesis-sos-podcast",
      podcast: {
        participants: "Julian Rodgers 对谈 Bob Coover 与 Anthony Marinelli",
        duration: "45 分钟",
        listenUrl: "https://share.transistor.fm/e/abe3463b"
      },
      tags: ["播客", "波表合成", "单周期波形", "合成器", "声音设计"]
    },
    {
      id: "met-immaterial-stone-podcast",
      image: {
        src: "https://images.metmuseum.org/CRDImages/es/web-large/DP338629.jpg",
        alt: "Tullio Lombardo 的大理石雕像《亚当》，大都会艺术博物馆藏",
        credit: "The Met · 馆藏开放原图",
        page: "https://www.metmuseum.org/art/collection/search/197822",
        license: "https://www.metmuseum.org/hubs/open-access",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "fashion-art",
      title: "《亚当》摔碎后，大都会博物馆如何用十二年修好它？",
      summary: "这座文艺复兴时期的大理石雕像于 2002 年摔碎。两位藏品修复师回忆如何找齐、比对碎片，凭雕刻留下的工具痕迹辨认它们原来所在的位置，直到雕像重新展出。",
      source: "Immaterial · The Met",
      sourceType: "播客",
      publishedAt: "2024-06-04",
      evidence: "播客 · 长听",
      peerReviewed: false,
      url: "https://www.metmuseum.org/perspectives/immaterial-stone",
      podcast: {
        participants: "Camille Dungy 对谈 The Met 修复师 Carolyn Riccardelli、Jack Soultanian 等",
        duration: "43 分钟",
        listenUrl: "https://omny.fm/shows/immaterial/stone"
      },
      tags: ["播客", "艺术品修复", "大理石", "雕塑", "文艺复兴"]
    },
    {
      id: "yogic-studies-yoga-machine-podcast",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/gJ5ZrlBu78s",
        alt: "The Yogic Studies Podcast 第 56 集官方视频封面",
        credit: "Yogic Studies · 官方节目封面",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "yoga-science",
      topic: "哲学",
      title: "瑜伽也可以是一种技术吗？从古典练习到智能设备",
      summary: "瑜伽研究者 Mark Singleton 从梵语词义讲起，把古典瑜伽对身体能力的追求与今天的智能设备放在一起看，追问把练习当作技术时，有哪些修行目标容易被忽略。本集也介绍了嘉宾的课程。",
      source: "The Yogic Studies Podcast #56",
      sourceType: "播客",
      publishedAt: "2026-07-13",
      evidence: "播客 · 长听",
      peerReviewed: false,
      url: "https://www.yogicstudies.com/blog/56-mark-singleton-yoga-machine-technology-transhumanism-and-transcendence",
      podcast: {
        participants: "Seth Powell 对谈 Mark Singleton",
        duration: "55 分钟",
        listenUrl: "https://podcast.yogicstudies.com/1046752/episodes/19459842-56-mark-singleton-yoga-machine-technology-transhumanism-and-transcendence"
      },
      tags: ["播客", "瑜伽哲学", "瑜伽史", "智能设备", "身体训练"]
    },
    {
      id: "ultrasound-wristband",
      image: {
        license: "https://creativecommons.org/licenses/by-nc-nd/4.0/",
        display: "crop",
        src: "https://news.mit.edu/sites/default/files/images/202603/MIT-Hand-Tracker-01-press.jpg",
        alt: "研究人员操作机械手",
        credit: "Melanie Gonick / MIT News · 展示时裁切"
      },
      issueDate: "2026-12-07",
      category: "emerging-tech",
      title: "超声腕带把手部肌腱运动实时翻译成机器人动作",
      summary: "MIT 团队开发可穿戴超声腕带，以腕部肌肉、肌腱和韧带的动态图像推断五指与手掌姿态，可用于机器人手控制与 VR/AR 交互。报道来自研究机构新闻页面，并指向相应科研工作。",
      source: "MIT News",
      sourceType: "研究机构媒体",
      publishedAt: "2026-03-25",
      evidence: "机构报道",
      peerReviewed: false,
      url: "https://news.mit.edu/2026/wristband-enables-wearers-control-robotic-hand-with-own-movements-0325",
      tags: ["可穿戴", "超声", "机器人手", "人机交互"]
    },
    {
      id: "rapid-visual-learning-neurons",
      image: {
        license: "https://creativecommons.org/licenses/by-nc-nd/4.0/",
        display: "contain",
        src: "https://media.springernature.com/m685/springer-static/image/art%3A10.1038%2Fs41593-026-02496-6/MediaObjects/41593_2026_2496_Fig1_HTML.png",
        alt: "论文图 1：快速视觉学习研究",
        credit: "Armendariz 等 / Nature Neuroscience · 图 1"
      },
      issueDate: "2026-12-07",
      category: "brain-cognition",
      title: "单次快速学习如何重塑人类视觉识别",
      topic: "研究资讯",
      summary: "研究在参与者学习辨认退化图像时记录枕叶皮层与内侧颞叶的单神经元活动。结果显示，新形成的视觉信息会改变神经元反应与知觉，但不同区域在处理时序上存在差异。",
      source: "Nature Neuroscience",
      sourceType: "学术期刊",
      publishedAt: "2026-11-04",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://www.nature.com/articles/s41593-026-02496-6",
      tags: ["知觉学习", "单神经元", "视觉识别", "记忆"]
    },
    {
      id: "arthur-hnatek-undertow",
      image: {
        embed: "https://bandcamp.com/EmbeddedPlayer/album=754916145/size=large/bgcol=ffffff/linkcol=0687f5/minimal=true/transparent=true/",
        alt: "Arthur Hnatek 的 Undertow EP 原版封面与 Bandcamp 播放器",
        credit: "Arthur Hnatek / Bandcamp · Undertow 原版封面",
        license: "https://get.bandcamp.help/en/articles/15263071-how-do-i-create-a-bandcamp-embedded-player",
        display: "square"
      },
      issueDate: "2026-12-07",
      category: "music-tech",
      title: "从现场鼓击到左场 Techno：把制作变成一次演奏",
      summary: "鼓手 Arthur Hnatek 讨论如何用 Ableton Live、硬件采样器与自训练 AI，把即兴鼓演奏转化为电子音乐素材。他的核心不是“让 AI 代写”，而是围绕身体节奏搭建可重复表演的制作系统。",
      source: "MusicRadar",
      sourceType: "专业媒体",
      publishedAt: "2026-12-01",
      evidence: "人物访谈",
      peerReviewed: false,
      url: "https://www.musicradar.com/music-tech/everything-starts-from-the-drums-how-arthur-hnatek-turns-live-drum-jams-into-leftfield-techno-using-ableton-hardware-samplers-and-self-trained-ai",
      tags: ["Ableton Live", "鼓", "采样器", "AI 音乐"]
    },
    {
      id: "moma-bold-is-better",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/0/0a/April_Greiman_in_Studio.png",
        alt: "设计师 April Greiman 在工作室",
        credit: "MadeInSpace.la · 设计师工作室原照 · CC BY-SA 4.0",
        page: "https://commons.wikimedia.org/wiki/File:April_Greiman_in_Studio.png",
        license: "https://creativecommons.org/licenses/by-sa/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-07",
      category: "fashion-art",
      title: "Bold Is Better 重看 1980—90 年代设计的叙事与材料实验",
      summary: "MoMA 公布一场涵盖家具、灯具、平面、纺织、时尚、影像、科技与工艺的设计展。近 150 件作品将后现代叙事、消费文化与材料实验并置，观察两段关键十年如何塑造当代设计语言。",
      source: "The Museum of Modern Art",
      sourceType: "美术馆官方",
      publishedAt: "2026-11-16",
      evidence: "官方公告",
      peerReviewed: false,
      url: "https://press.moma.org/wp-content/uploads/2026/11/Press-Release_Bold-Is-Better_Announcement_2026-11-16.pdf",
      tags: ["设计史", "后现代", "材料", "时尚"]
    },
    {
      id: "yoga-anxiety-rct",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/9/9f/Shavasana.jpg",
        alt: "练习者平躺展示研究中的挺尸式",
        credit: "Joseph Renger · 挺尸式示意 · CC BY-SA 3.0",
        page: "https://commons.wikimedia.org/wiki/File:Shavasana.jpg",
        license: "https://creativecommons.org/licenses/by-sa/3.0/",
        display: "contain"
      },
      issueDate: "2026-12-07",
      category: "yoga-science",
      topic: "科学",
      title: "慢速调息与挺尸式作为焦虑常规治疗的辅助方案",
      summary: "一项随机对照试验将慢速调息与挺尸式加入常规精神科治疗，八周后观察到焦虑程度、生活质量、皮质醇与 BDNF 的组间变化。150 人入组、112 人完成；炎症与代谢指标经校正后未达显著。",
      source: "International Journal of Yoga Therapy / PubMed",
      sourceType: "随机对照试验",
      publishedAt: "2026-07-28",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://pubmed.ncbi.nlm.nih.gov/42526897/",
      tags: ["调息", "焦虑", "RCT", "BDNF"]
    },
    {
      id: "multimodal-bci-communication",
      image: {
        license: "https://creativecommons.org/licenses/by/4.0/",
        display: "contain",
        src: "https://media.springernature.com/m685/springer-static/image/art%3A10.1038%2Fs41593-026-02446-2/MediaObjects/41593_2026_2446_Fig1_HTML.png",
        alt: "论文图 1：语言与手势同步解码研究",
        credit: "Brosler 等 / Nature Neuroscience · 图 1"
      },
      issueDate: "2026-12-06",
      category: "emerging-tech",
      title: "同一套皮层植入信号可同时解码语言与手势",
      summary: "研究显示，高密度皮层电图植入可并行支持言语与手势解码，为瘫痪人群提供更接近日常交流的多模态脑机接口路径。该研究发表于 Nature Neuroscience，属于同行评审论文，而非预印本。",
      source: "Nature Neuroscience",
      sourceType: "学术期刊",
      publishedAt: "2026-09-14",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://www.nature.com/articles/s41593-026-02446-2",
      tags: ["脑机接口", "语言解码", "手势", "神经假体"]
    },
    {
      id: "generative-ai-cognitive-neuroscience",
      image: {
        license: "https://creativecommons.org/licenses/by/4.0/",
        display: "contain",
        src: "https://media.springernature.com/m685/springer-static/image/art%3A10.1038%2Fs42003-026-10642-w/MediaObjects/42003_2026_10642_Fig1_HTML.png",
        alt: "文章图 1：认知神经科学方法框架",
        credit: "Beste 与 Safavi / Communications Biology · 图 1，部分图示源自 SciDraw"
      },
      issueDate: "2026-12-06",
      category: "brain-cognition",
      title: "生成式 AI 能否把认知神经科学从相关图谱推向机制解释？",
      topic: "研究资讯",
      summary: "这篇观点文章主张，以生成模型和神经几何研究认知状态之间的变换，或可补足传统差异对比方法的局限。它提出的是方法论框架，不是实证试验结果；阅读时应把“愿景”与“已验证发现”区分开。",
      source: "Communications Biology",
      sourceType: "学术期刊·观点",
      publishedAt: "2026-07-08",
      evidence: "同行评审观点",
      peerReviewed: true,
      url: "https://www.nature.com/articles/s42003-026-10642-w",
      tags: ["生成式 AI", "神经几何", "方法论", "认知科学"]
    },
    {
      id: "ai-electronic-instruments",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/1/1a/Digitakt_II.jpg",
        alt: "MusicRadar 报道中提到的 Elektron Digitakt II 采样器",
        credit: "Systemtechniker · 文中提到的 Elektron Digitakt II · CC BY-SA 4.0",
        page: "https://commons.wikimedia.org/wiki/File:Digitakt_II.jpg",
        license: "https://creativecommons.org/licenses/by-sa/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-06",
      category: "music-tech",
      title: "AI 正在改变电子乐器固件与社区开发的边界",
      summary: "MusicRadar 采访 Elektron 等从业者，讨论生成式工具如何降低固件改造门槛，让爱好者能更快扩展硬件能力。报道也提醒兼容性、项目损坏与厂商支持边界仍是现实风险。",
      source: "MusicRadar",
      sourceType: "专业媒体",
      publishedAt: "2026-11-25",
      evidence: "行业报道",
      peerReviewed: false,
      url: "https://www.musicradar.com/music-tech/300-nerds-with-claude-are-going-to-outcompete-any-synth-manufacturer-on-the-market-the-ai-revolution-is-coming-for-your-electronic-instruments",
      tags: ["固件", "合成器", "AI 编程", "Elektron"]
    },
    {
      id: "met-extraordinary-fashion",
      image: {
        embed: "https://player.vimeo.com/video/918853687?h=44401685f6&dnt=1",
        alt: "The Met 展览开篇展出的 Undercover 系列《Watching a Working Woman》秀场原片",
        credit: "UNDERCOVER · 展览开篇所选系列的官方秀场记录",
        license: "https://undercoverism.com/collections/seasons/womens/2024AW"
      },
      issueDate: "2026-12-06",
      category: "fashion-art",
      title: "extraORDINARY：从牛仔裤、纸张与金属重看日常服饰",
      summary: "大都会艺术博物馆公布服装学院 2027 年春季展，以“熟悉形式”和“普通材料”为线索，观察设计师如何通过比例、结构、回收与再利用，让日常衣物和物件获得新的文化含义。",
      source: "The Metropolitan Museum of Art",
      sourceType: "博物馆官方",
      publishedAt: "2026-11-05",
      evidence: "官方公告",
      peerReviewed: false,
      url: "https://www.metmuseum.org/press-releases/extraordinary",
      tags: ["服装", "材料实验", "再利用", "展览"]
    },
    {
      id: "yoga-cardiometabolic-meta",
      image: {
        license: "https://creativecommons.org/licenses/by/4.0/",
        display: "contain",
        src: "https://journals.plos.org/globalpublichealth/article/figure/image?size=medium&id=10.1371/journal.pgph.0006174.g004",
        alt: "原论文图 4：瑜伽干预对血压影响的荟萃分析",
        credit: "Wasityastuti 等 / PLOS Global Public Health · 图 4",
        page: "https://journals.plos.org/globalpublichealth/article?id=10.1371/journal.pgph.0006174#pgph-0006174-g004"
      },
      issueDate: "2026-12-06",
      category: "yoga-science",
      topic: "科学",
      title: "瑜伽与心代谢健康：血压证据较稳，其他指标仍有不确定性",
      summary: "系统综述纳入 30 项随机试验，其中 23 项、2313 人进入荟萃分析。结果提示收缩压和舒张压有中等质量证据支持的小幅改善；血脂效应低于最小临床重要差异，葡萄糖、氧化还原和炎症证据仍不确定。",
      source: "PLOS Global Public Health / PubMed",
      sourceType: "系统综述与荟萃分析",
      publishedAt: "2026-04-22",
      evidence: "同行评审",
      peerReviewed: true,
      url: "https://pubmed.ncbi.nlm.nih.gov/42018531/",
      tags: ["瑜伽", "血压", "代谢", "Meta 分析"]
    },
    {
      id: "openai-gpt54-x",
      image: {
        embed: "https://www.youtube-nocookie.com/embed/YICiHiU2GBU",
        alt: "OpenAI 研究员演示 GPT-5.4 Thinking 的计算机操作能力",
        credit: "OpenAI · GPT-5.4 官方演示",
        license: "https://support.google.com/youtube/answer/171780"
      },
      issueDate: "2026-12-08",
      category: "emerging-tech",
      title: "OpenAI 公布 GPT-5.4 的上线范围",
      summary: "OpenAI 在 X 宣布向 ChatGPT 推出 GPT-5.4 Thinking 和 Pro，并在 API 与 Codex 提供 GPT-5.4。官网同步介绍模型在推理、编程和工具使用方面的改进，相关测试数据由发布方提供。",
      source: "OpenAI @OpenAI · X",
      sourceType: "机构官方账号",
      publishedAt: "2026-03-06",
      dateLabel: "北京时间",
      evidence: "官方社媒帖",
      peerReviewed: false,
      url: "https://x.com/OpenAI/status/2029620619743219811",
      supportingSource: { label: "官网公告", url: "https://openai.com/index/introducing-gpt-5-4/" },
      tags: ["AI", "大模型", "GPT-5.4"]
    },
    {
      id: "cnn-ai-wearables",
      image: {
        src: "./images/plaud-notepin-s.jpg",
        alt: "CNN 实测的 Plaud NotePin S 及其腕带、夹扣和挂绳",
        credit: "Plaud · NotePin S 官方媒体原图",
        page: "https://www.plaud.ai/pages/plaud-media-kit-download",
        license: "https://www.plaud.ai/pages/plaud-media-kit-download",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "emerging-tech",
      title: "CNN 试用三款 AI 穿戴设备，谈便利与录音同意",
      summary: "CNN 科技编辑 Lisa Eadicicco 试用 Ray-Ban Meta 眼镜、Bee Pioneer 腕带和 Plaud NotePin S。她分享免掏手机查询地标的便利，也谈到录音设备需要取得对方同意，以及日常使用中的社交阻力。",
      source: "CNN · Connect the World",
      sourceType: "权威媒体",
      publishedAt: "2026-07-27",
      dateLabel: "播出",
      evidence: "媒体实测访谈",
      peerReviewed: false,
      url: "https://transcripts.cnn.com/show/ctw/date/2026-07-27/segment/02",
      tags: ["智能眼镜", "可穿戴", "AI", "隐私"]
    },
    {
      id: "atlas-product-youtube",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/4/49/Boston_Dynamics_Atlas_%284%29.jpg",
        alt: "波士顿动力 Atlas 人形机器人在现代汽车 Goyang 展出",
        credit: "Damian B Oh · Atlas 展示实拍 · CC BY-SA 4.0",
        page: "https://commons.wikimedia.org/wiki/File:Boston_Dynamics_Atlas_(4).jpg",
        license: "https://creativecommons.org/licenses/by-sa/4.0/",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "emerging-tech",
      title: "波士顿动力发布 Atlas 量产版功能演示",
      summary: "Boston Dynamics 在官方 YouTube 频道发布量产版 Atlas 的功能短片。同日发布的 CES 公告介绍了工业应用定位，以及向现代汽车和 Google DeepMind 交付的计划。",
      source: "Boston Dynamics · YouTube",
      sourceType: "企业官方频道",
      publishedAt: "2026-01-05",
      evidence: "官方演示视频",
      peerReviewed: false,
      url: "https://www.youtube.com/watch?v=rrUHZKlrxms",
      supportingSource: { label: "官网公告", url: "https://bostondynamics.com/blog/boston-dynamics-unveils-new-atlas-robot-to-revolutionize-industry/" },
      tags: ["智能硬件", "人形机器人", "CES", "Atlas"]
    },
    {
      id: "lululemon-summer-series",
      image: {
        src: "https://upload.wikimedia.org/wikipedia/commons/d/d2/Yogahands.jpg",
        alt: "lululemon 瑜伽课资料照，学员双手在胸前合十",
        credit: "Pat Young / lululemon athletica · 品牌瑜伽课资料照（2011）· CC BY 2.0",
        page: "https://commons.wikimedia.org/wiki/File:Yogahands.jpg",
        license: "https://creativecommons.org/licenses/by/2.0/",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "yoga-science",
      topic: "商业",
      title: "lululemon 用社区课程拓展品牌触达",
      summary: "lululemon 的北美 Summer Series 涵盖瑜伽、普拉提和塑形课程。品牌新闻稿称，活动共提供五万个免费名额，并由合作教练带课。这是一个瑜伽服饰品牌通过线下活动经营社群的案例。",
      source: "lululemon · Fitt Insider",
      sourceType: "品牌新闻稿",
      publishedAt: "2026-07-23",
      evidence: "企业披露",
      peerReviewed: false,
      url: "https://insider.fitt.co/press-release/lululemon-summer-series-50000-free-yoga-pilates-spots-one-incredible-summer/",
      supportingSource: { label: "品牌活动页", url: "https://shop.lululemon.com/story/summer-series" },
      tags: ["瑜伽商业", "品牌", "社区课程"]
    },
    {
      id: "soas-yoga-sutra-authorship",
      image: {
        license: "https://creativecommons.org/publicdomain/zero/1.0/",
        src: "https://ids.si.edu/ids/deliveryService?id=FS-S2018.1.26_001crop",
        alt: "史密森尼国立亚洲艺术博物馆馆藏绘画，SOAS 讲座页采用同件作品",
        credit: "Smithsonian National Museum of Asian Art · S2018.1.26 · CC0",
        page: "https://asia.si.edu/explore-art-culture/collections/search/edanmdm:fsg_S2018.1.26/"
      },
      issueDate: "2026-12-08",
      category: "yoga-science",
      topic: "哲学",
      title: "《瑜伽经》与最早的注释出自同一作者吗？",
      summary: "SOAS 瑜伽研究中心邀请 Philipp André Maas 讨论《瑜伽经》与早期注释《瑜伽论》的作者问题。讲座对照单一作者的证据与反对意见，说明这场争论如何影响我们理解经典中的冥想与解脱观。",
      source: "SOAS Centre of Yoga Studies",
      sourceType: "大学研究中心",
      publishedAt: "2026-11-30",
      dateLabel: "讲座",
      evidence: "学术讲座",
      peerReviewed: false,
      url: "https://www.soas.ac.uk/about/event/authorship-yoga-sutra-and-its-oldest-commentary",
      supportingSource: { label: "讲座回放", url: "https://yso.soas.ac.uk/product/the-authorship-of-the-yoga-sutra-and-its-oldest-commentary-philipp-maas/" },
      tags: ["瑜伽哲学", "帕坦伽利", "瑜伽经", "文本研究"]
    },
    {
      id: "book-how-we-learn-dehaene",
      image: {
        src: "https://images2.penguinrandomhouse.com/cover/9780525559900",
        alt: "《How We Learn》Penguin Books 英文平装版原封面",
        credit: "Penguin Books · 推荐版本的官方书封",
        license: "https://www.penguinrandomhouse.biz/media/digital",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "brain-cognition",
      topic: "书籍推荐",
      title: "How We Learn",
      book: { author: "Stanislas Dehaene", edition: "英文平装版", isbn: "9780525559900" },
      summary: "适合从学习机制入门。Dehaene 用注意、主动参与、错误反馈和巩固四个方面解释学习怎么发生。想把认知科学用到备课或自学，可以从书中讨论反馈和巩固的章节读起。",
      source: "Penguin Books",
      sourceType: "出版社",
      publishedAt: "2021-02-02",
      dateLabel: "出版",
      evidence: "科普读物",
      peerReviewed: false,
      url: "https://www.penguinrandomhouse.com/books/579922/how-we-learn-by-stanislas-dehaene/",
      tags: ["学习", "注意力", "反馈", "记忆巩固"]
    },
    {
      id: "book-seven-sins-of-memory",
      image: {
        src: "https://books.google.com/books/content?id=ffQNzgEACAAJ&printsec=frontcover&img=1&zoom=1",
        alt: "《The Seven Sins of Memory》Mariner Books 2021 年修订版原封面",
        credit: "Mariner Books / Mark Robinson · Google 图书版封面",
        page: "https://books.google.com/books?id=ffQNzgEACAAJ",
        license: "https://developers.google.com/books/docs/dynamic-links",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "brain-cognition",
      topic: "书籍推荐",
      title: "The Seven Sins of Memory",
      book: { author: "Daniel L. Schacter", edition: "20 周年修订版", isbn: "9780358325680" },
      summary: "适合从日常记错的经验理解记忆研究。Schacter 讨论了七类记忆偏差，例如记住内容却记错出处，以及事后暗示如何改变回忆。修订版也把这些问题放到社交媒体和错误信息的语境里。",
      source: "Mariner Books",
      sourceType: "出版社",
      publishedAt: "2021-09-14",
      dateLabel: "出版",
      evidence: "科普读物",
      peerReviewed: false,
      url: "https://www.harpercollins.com/products/the-seven-sins-of-memory-updated-edition-daniel-l-schacter",
      supportingSource: { label: "版本信息", url: "https://mitpressbookstore.mit.edu/book/9780358325680" },
      tags: ["记忆", "遗忘", "认知偏差"]
    },
    {
      id: "book-being-you-anil-seth",
      image: {
        src: "https://images1.penguinrandomhouse.com/cover/9781524742874",
        alt: "《Being You》Dutton 英文精装版原封面",
        credit: "Dutton · 推荐版本的官方书封",
        license: "https://www.penguinrandomhouse.biz/media/digital",
        display: "contain"
      },
      issueDate: "2026-12-08",
      category: "brain-cognition",
      topic: "书籍推荐",
      title: "Being You",
      book: { author: "Anil Seth", edition: "英文精装版", isbn: "9781524742874" },
      summary: "适合对知觉、身体感与自我意识好奇的读者。Seth 从大脑怎样用感觉信号校正预测讲起，再讨论身体如何参与塑造自我体验。可以顺着书里的实验例子，看看证据能支持哪些解释，还有哪些问题仍待回答。",
      source: "Dutton",
      sourceType: "出版社",
      publishedAt: "2021-10-19",
      dateLabel: "出版",
      evidence: "科普读物",
      peerReviewed: false,
      url: "https://www.penguinrandomhouse.com/books/566315/being-you-by-anil-seth/",
      tags: ["意识", "知觉", "自我", "预测加工"]
    }
  ]
};
