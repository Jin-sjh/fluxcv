/**
 * 内置常见公司 Logo 库（变更 resume-school-tags-company-logos）。
 * 图标为各公司官方标志的静态图片（SVG/PNG，部分来自 Simple Icons、Wikimedia Commons、公司官网等公开资源），
 * 打包在 `public/company-logos/`，离线可用。
 */

export interface CompanyLogoItem {
  name: string;
  aliases: readonly string[];
  logo: string;
}

export const COMPANY_LOGO_LIBRARY: readonly CompanyLogoItem[] = [
  { name: "字节跳动", aliases: ["字节", "bytedance", "抖音", "今日头条", "飞书"], logo: "/company-logos/bytedance.svg" },
  { name: "腾讯", aliases: ["tencent", "qq"], logo: "/company-logos/tencent.png" },
  { name: "微信", aliases: ["wechat", "weixin"], logo: "/company-logos/wechat.svg" },
  { name: "阿里巴巴", aliases: ["阿里", "alibaba", "蚂蚁"], logo: "/company-logos/alibabadotcom.svg" },
  { name: "淘宝", aliases: ["taobao", "天猫"], logo: "/company-logos/taobao.svg" },
  { name: "支付宝", aliases: ["alipay"], logo: "/company-logos/alipay.svg" },
  { name: "百度", aliases: ["baidu"], logo: "/company-logos/baidu.svg" },
  { name: "美团", aliases: ["meituan", "大众点评"], logo: "/company-logos/meituan.svg" },
  { name: "华为", aliases: ["huawei"], logo: "/company-logos/huawei.svg" },
  { name: "小米", aliases: ["xiaomi"], logo: "/company-logos/xiaomi.svg" },
  { name: "哔哩哔哩", aliases: ["bilibili", "b站"], logo: "/company-logos/bilibili.svg" },
  { name: "小红书", aliases: ["xiaohongshu", "rednote"], logo: "/company-logos/xiaohongshu.svg" },
  { name: "快手", aliases: ["kuaishou"], logo: "/company-logos/kuaishou.svg" },
  { name: "携程", aliases: ["ctrip", "trip.com"], logo: "/company-logos/ctrip.svg" },
  { name: "微软", aliases: ["microsoft"], logo: "/company-logos/microsoft.svg" },
  { name: "谷歌", aliases: ["google"], logo: "/company-logos/google.svg" },
  { name: "亚马逊", aliases: ["amazon"], logo: "/company-logos/amazon.svg" },
  { name: "OpenAI", aliases: ["openai", "chatgpt"], logo: "/company-logos/openai.svg" },
  { name: "Anthropic", aliases: ["anthropic", "claude"], logo: "/company-logos/anthropic.svg" },
  { name: "苹果", aliases: ["apple"], logo: "/company-logos/apple.svg" },
  { name: "知乎", aliases: ["zhihu"], logo: "/company-logos/zhihu.svg" },
  { name: "微博", aliases: ["weibo", "sinaweibo"], logo: "/company-logos/sinaweibo.svg" },
  { name: "豆瓣", aliases: ["douban"], logo: "/company-logos/douban.svg" },
  { name: "大疆", aliases: ["dji"], logo: "/company-logos/dji.svg" },
];

function matchesQuery(item: CompanyLogoItem, query: string): boolean {
  return [item.name, ...item.aliases].some((word) => word.toLowerCase().includes(query));
}

/** 按名称/别名搜索内置 Logo；传入当前条目的组织名时把命中的公司排在前面。 */
export function searchCompanyLogos(query: string, suggestedName = ""): CompanyLogoItem[] {
  const keyword = query.trim().toLowerCase();
  const matched = COMPANY_LOGO_LIBRARY.filter((item) =>
    keyword ? matchesQuery(item, keyword) : true
  );
  const suggestion = suggestedName.trim().toLowerCase();
  if (!suggestion) return matched;
  const isSuggested = (item: CompanyLogoItem) =>
    [item.name, ...item.aliases].some(
      (word) => suggestion.includes(word.toLowerCase()) || word.toLowerCase().includes(suggestion)
    );
  return [...matched].sort((a, b) => Number(isSuggested(b)) - Number(isSuggested(a)));
}
