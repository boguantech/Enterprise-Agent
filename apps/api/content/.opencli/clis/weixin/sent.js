import { AuthRequiredError } from '@jackwener/opencli/errors';
import { cli, Strategy } from '@jackwener/opencli/registry';

const DOMAIN = 'mp.weixin.qq.com';

export const sentCommand = cli({
    site: 'weixin',
    name: 'sent',
    access: 'read',
    description: '读取微信公众号已发送图文列表（只读）',
    domain: DOMAIN,
    strategy: Strategy.COOKIE,
    browser: true,
    navigateBefore: false,
    args: [{ name: 'limit', type: 'int', default: 20, help: '最多显示条数' }],
    columns: ['Index', 'Title', 'Time', 'id', 'url'],
    func: async (page, kwargs) => {
        await page.goto('https://mp.weixin.qq.com/');
        await page.wait(3);
        const token = await page.evaluate(`(window.location.href.match(/token=(\\d+)/)||[])[1]`);
        if (!token) throw new AuthRequiredError(DOMAIN, '读取已发送内容需要已登录的 mp.weixin.qq.com 会话');
        await page.goto(`https://mp.weixin.qq.com/cgi-bin/appmsg?begin=0&count=${kwargs.limit}&type=9&action=list_ex&token=${token}&lang=zh_CN`);
        await page.wait(4);
        const rows = await page.evaluate(`(() => {
            const out = [];
            const nodes = document.querySelectorAll('.weui-desktop-card, [class*=appmsg_item], [class*=list_item], tr');
            let index = 0;
            for (const node of nodes) {
                const titleEl = node.querySelector('[class*=title] a, [class*=title], h4');
                const title = titleEl ? titleEl.textContent.trim() : '';
                if (!title || title === '内容' || title.length >= 100) continue;
                const href = node.querySelector('a[href]')?.href || '';
                const source = [href, node.outerHTML || ''].join(' ');
                const idMatch = source.match(/(?:appmsgid|appMsgId|appmsg_id|mid)[=\\"':\\s]+([0-9]+)/i);
                const timeEl = node.querySelector('[class*=time], [class*=tips], td:nth-child(2)');
                out.push({ Index: ++index, Title: title, Time: timeEl ? timeEl.textContent.trim().replace(/\\s+/g, ' ') : '', id: idMatch ? idMatch[1] : null, url: href || null });
                if (out.length >= ${kwargs.limit}) break;
            }
            return out;
        })()`);
        return Array.isArray(rows) ? rows : [];
    },
});
