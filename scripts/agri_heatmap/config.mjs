// 农产品热力图 · 品种与分组配置
// 分组口径：按商品大类跨交易所归并（便于跨市场比价/套利观察）
//
// ⚠⚠ 关键口径警告（2026-12-15 修正，务必先读）⚠⚠
// 此前外盘用 TradingView 的「连续合约 1!」取价，实测发现涨跌幅严重失真：
//   ICE11号糖  SB1!  +3.30%  vs 真实 SBH2027  +1.08%   （差 2.22pp）
//   伦敦白糖    W1!   +2.18%  vs 真实 WH2027   +0.30%   （差 1.88pp）
//   ICE2号棉   CT1!  -0.48%  vs 真实 CTH2027  -1.49%   （差 1.02pp）
//   瘦肉猪     HE1!   +2.98%  vs 真实 HEG2027  -0.45%   （差 3.42pp，符号反转）
//   活牛       LE1!   -0.80%  vs 真实 LEG2027  +0.40%   （差 1.20pp，符号反转）
// 原因：TV 的 `1!` 连续合约价格经过回填调整（back-adjusted），绝对价与涨跌幅都不等于
// 当前主力合约的真实报价。**因此外盘一律不得使用 `1!`，必须写死真实交割月合约。**
// 校验基准：新浪 hf_RS（美国原糖）17.753 / 昨收 17.570 = +1.04%，与 SBH2027 的 +1.08% 吻合。
//
// 另一个坑：TV 的品种英文描述跨所重名——「White Sugar Futures」既是 ZCE 郑糖也是
// ICEEUR 伦敦白糖；`ZS` 在 LME 是锌、在 CBOT 才是大豆。故外盘符号必须带交易所前缀精确匹配。
//
// 换月维护：下列外盘合约写死了交割月，进入交割月前一两个月需按持仓量重新挑主力。
// 运行 `node scripts/agri_heatmap/check_contracts.mjs` 可打印当前主力合约与配置的差异。

export const GROUPS = [
  { id: 'sugar',     name: '糖',       en: 'Sugar' },
  { id: 'cotton',    name: '棉花',      en: 'Cotton' },
  { id: 'oils',      name: '油脂',      en: 'Vegetable Oils' },
  { id: 'oilseed',   name: '油籽与粕',   en: 'Oilseeds & Meal' },
  { id: 'grains',    name: '谷物',      en: 'Grains' },
  { id: 'softs',     name: '软商品',     en: 'Softs' },
  { id: 'livestock', name: '畜产品',     en: 'Livestock' },
  { id: 'specialty', name: '农副',      en: 'Specialty' },
];

// src: sina = 新浪（国内 nf_* / 外盘 hf_*；强制 Referer，仅服务端可取）
//      tv   = TradingView，**只用于真实交割月合约**（严禁 1!）
// contract: 真实交割月，界面上会显示，便于事后核对
// fallback: 权重兜底值（持仓量，手）
export const SYMBOLS = [
  // ---------- 糖 ----------
  { id: 'SR',  name: '郑糖',      ex: 'CZCE',   grp: 'sugar',     src: 'sina', code: 'nf_SR0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'SB',  name: 'ICE 11号糖', ex: 'ICE',   grp: 'sugar',     src: 'tv',   code: 'ICEUS:SBH2027', contract: 'SBH2027 3月', unit: '美分/磅',   dec: 2, fallback: 487145 },
  { id: 'W',   name: '伦敦白糖',   ex: 'ICE EU', grp: 'sugar',    src: 'tv',   code: 'ICEEUR:WH2027', contract: 'WH2027 3月',  unit: '美元/吨',    dec: 2, fallback: 67470 },

  // ---------- 棉花 ----------
  { id: 'CF',  name: '郑棉',      ex: 'CZCE',   grp: 'cotton',    src: 'sina', code: 'nf_CF0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'CT',  name: 'ICE 2号棉', ex: 'ICE',    grp: 'cotton',    src: 'tv',   code: 'ICEUS:CTH2027', contract: 'CTH2027 3月', unit: '美分/磅',   dec: 2, fallback: 156541 },
  { id: 'CY',  name: '棉纱',      ex: 'CZCE',   grp: 'cotton',    src: 'sina', code: 'nf_CY0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },

  // ---------- 油脂 ----------
  { id: 'Y',   name: '豆油',      ex: 'DCE',    grp: 'oils',      src: 'sina', code: 'nf_Y0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'P',   name: '棕榈油',    ex: 'DCE',    grp: 'oils',      src: 'sina', code: 'nf_P0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'OI',  name: '菜油',      ex: 'CZCE',   grp: 'oils',      src: 'sina', code: 'nf_OI0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'ZL',  name: 'CBOT 豆油', ex: 'CBOT',   grp: 'oils',      src: 'tv',   code: 'CBOT:ZLH2027',  contract: 'ZLH2027 3月', unit: '美分/磅',   dec: 2, fallback: 201404 },

  // ---------- 油籽与粕 ----------
  { id: 'A',   name: '豆一',      ex: 'DCE',    grp: 'oilseed',   src: 'sina', code: 'nf_A0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'B',   name: '豆二',      ex: 'DCE',    grp: 'oilseed',   src: 'sina', code: 'nf_B0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'M',   name: '豆粕',      ex: 'DCE',    grp: 'oilseed',   src: 'sina', code: 'nf_M0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'RM',  name: '菜粕',      ex: 'CZCE',   grp: 'oilseed',   src: 'sina', code: 'nf_RM0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'RS',  name: '菜籽',      ex: 'CZCE',   grp: 'oilseed',   src: 'sina', code: 'nf_RS0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'PK',  name: '花生',      ex: 'CZCE',   grp: 'oilseed',   src: 'sina', code: 'nf_PK0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'ZS',  name: 'CBOT 大豆', ex: 'CBOT',   grp: 'oilseed',   src: 'tv',   code: 'CBOT:ZSH2027',  contract: 'ZSH2027 3月', unit: '美分/蒲',   dec: 2, fallback: 333522 },
  { id: 'ZM',  name: 'CBOT 豆粕', ex: 'CBOT',   grp: 'oilseed',   src: 'tv',   code: 'CBOT:ZMH2027',  contract: 'ZMH2027 3月', unit: '美元/短吨',  dec: 2, fallback: 241807 },

  // ---------- 谷物 ----------
  { id: 'C',   name: '玉米',      ex: 'DCE',    grp: 'grains',    src: 'sina', code: 'nf_C0',         contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'CS',  name: '玉米淀粉',  ex: 'DCE',    grp: 'grains',    src: 'sina', code: 'nf_CS0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'RR',  name: '粳米',      ex: 'DCE',    grp: 'grains',    src: 'sina', code: 'nf_RR0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'ZC',  name: 'CBOT 玉米', ex: 'CBOT',   grp: 'grains',    src: 'tv',   code: 'CBOT:ZCH2027',  contract: 'ZCH2027 3月', unit: '美分/蒲',   dec: 2, fallback: 860138 },
  { id: 'ZW',  name: 'CBOT 小麦', ex: 'CBOT',   grp: 'grains',    src: 'tv',   code: 'CBOT:ZWH2027',  contract: 'ZWH2027 3月', unit: '美分/蒲',   dec: 2, fallback: 305409 },
  { id: 'KE',  name: '硬红冬麦',  ex: 'CBOT',   grp: 'grains',    src: 'tv',   code: 'CBOT:KEH2027',  contract: 'KEH2027 3月', unit: '美分/蒲',   dec: 2, fallback: 163306 },
  { id: 'ZR',  name: 'CBOT 稻谷', ex: 'CBOT',   grp: 'grains',    src: 'tv',   code: 'CBOT:ZRF2027',  contract: 'ZRF2027 1月', unit: '美分/英担',  dec: 2, fallback: 9801 },
  { id: 'ZO',  name: 'CBOT 燕麦', ex: 'CBOT',   grp: 'grains',    src: 'tv',   code: 'CBOT:ZOH2027',  contract: 'ZOH2027 3月', unit: '美分/蒲',   dec: 2, fallback: 2436 },

  // ---------- 软商品 ----------
  { id: 'RU',  name: '天然橡胶',  ex: 'SHFE',   grp: 'softs',     src: 'sina', code: 'nf_RU0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'NR',  name: '20号胶',    ex: 'INE',    grp: 'softs',     src: 'sina', code: 'nf_NR0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'KC',  name: '咖啡',      ex: 'ICE',    grp: 'softs',     src: 'tv',   code: 'ICEUS:KCH2027', contract: 'KCH2027 3月', unit: '美分/磅',   dec: 2, fallback: 70259 },
  { id: 'CC',  name: '可可',      ex: 'ICE',    grp: 'softs',     src: 'tv',   code: 'ICEUS:CCH2027', contract: 'CCH2027 3月', unit: '美元/吨',    dec: 2, fallback: 74239 },
  { id: 'OJ',  name: '橙汁',      ex: 'ICE',    grp: 'softs',     src: 'tv',   code: 'ICEUS:OJF2027', contract: 'OJF2027 1月', unit: '美分/磅',   dec: 2, fallback: 5246 },

  // ---------- 畜产品 ----------
  { id: 'LH',  name: '生猪',      ex: 'DCE',    grp: 'livestock', src: 'sina', code: 'nf_LH0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'JD',  name: '鸡蛋',      ex: 'DCE',    grp: 'livestock', src: 'sina', code: 'nf_JD0',        contract: '主力连续',   unit: '元/500kg',   dec: 0 },
  { id: 'LE',  name: '活牛',      ex: 'CME',    grp: 'livestock', src: 'tv',   code: 'CME:LEG2027',   contract: 'LEG2027 2月', unit: '美分/磅',   dec: 2, fallback: 109340 },
  { id: 'GF',  name: '育肥牛',    ex: 'CME',    grp: 'livestock', src: 'tv',   code: 'CME:GFH2027',   contract: 'GFH2027 3月', unit: '美分/磅',   dec: 2, fallback: 20929 },
  { id: 'HE',  name: '瘦肉猪',    ex: 'CME',    grp: 'livestock', src: 'tv',   code: 'CME:HEG2027',   contract: 'HEG2027 2月', unit: '美分/磅',   dec: 3, fallback: 148507 },

  // ---------- 农副 ----------
  { id: 'AP',  name: '苹果',      ex: 'CZCE',   grp: 'specialty', src: 'sina', code: 'nf_AP0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
  { id: 'CJ',  name: '红枣',      ex: 'CZCE',   grp: 'specialty', src: 'sina', code: 'nf_CJ0',        contract: '主力连续',   unit: '元/吨',      dec: 0 },
];

export const SRC_LABEL = {
  sina: '新浪财经',
  tv: 'TradingView',
};
