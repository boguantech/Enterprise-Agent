import { AuthRequiredError } from '@jackwener/opencli/errors';
import { cli, Strategy } from '@jackwener/opencli/registry';

const WEIXIN_DOMAIN = 'mp.weixin.qq.com';

// Local override of the bundled adapter. It preserves the public Index/Title/Time
// columns while exposing identifiers and confirmation fields for the Content
// executor. Missing fields remain null; callers must not infer success from title.
export const draftsCommand = cli({
    site: 'weixin',
    name: 'drafts',
    access: 'read',
    description: '列出微信公众号草稿箱（含可用的编辑标识）',
    domain: WEIXIN_DOMAIN,
    strategy: Strategy.COOKIE,
    browser: true,
    navigateBefore: false,
    args: [
        { name: 'limit', type: 'int', default: 10, help: '最多显示条数' },
        { name: 'timeout', type: 'int', required: false, default: 60, help: 'Max seconds for the overall command (default: 60)' },
    ],
    columns: ['Index', 'Title', 'Time', 'id', 'status', 'url'],
    func: async (page, kwargs) => {
        await page.goto('https://mp.weixin.qq.com/');
        await page.wait(3);
        const token = await page.evaluate(`(window.location.href.match(/token=(\\d+)/)||[])[1]`);
        if (!token) throw new AuthRequiredError(WEIXIN_DOMAIN, '微信公众号草稿箱需要已登录的 mp.weixin.qq.com 会话');
        await page.goto(`https://mp.weixin.qq.com/cgi-bin/appmsg?begin=0&count=${kwargs.limit}&type=77&action=list_card&token=${token}&lang=zh_CN`);
        await page.wait(4);
        const drafts = await page.evaluate(`(() => {
            const out = [];
            const cards = document.querySelectorAll('.weui-desktop-card, [class*=appmsg_item], [class*=list_item], tr');
            let index = 0;
            for (const card of cards) {
                if (card.className && String(card.className).includes('card_new')) continue;
                const titleEl = card.querySelector('[class*=title] a, [class*=title], h4');
                const timeEl = card.querySelector('[class*=tips], [class*=time], td:nth-child(2)');
                const title = titleEl ? titleEl.textContent.trim() : '';
                if (!title || title === '内容' || title.length >= 80) continue;
                const href = card.querySelector('a[href]')?.href || '';
                const text = card.textContent.replace(/\\s+/g, ' ').trim();
                const attrs = Array.from(card.attributes || []).map(a => a.value).join(' ');
                const vm = card.__vue__ || card.closest('.publish_card_container')?.__vue__;
                const vmSource = vm?.source || vm?.$props?.source || vm?.list?.[0] || {};
                const editUrl = typeof vm?.editUrl === 'string' ? vm.editUrl : '';
                const source = [href, attrs, editUrl, card.outerHTML || ''].join(' ');
                const idMatch = source.match(/(?:appmsgid|appMsgId|appmsg_id|mid)[=\\"':\\s]+([0-9]+)/i);
                const id = idMatch ? idMatch[1] : null;
                const epoch = vmSource.update_time || vmSource.create_time || null;
                const platformTime = epoch && /^\\d+$/.test(String(epoch))
                    ? new Date(Number(epoch) * 1000).toISOString()
                    : null;
                let safeUrl = null;
                if (editUrl && id) {
                    const parsed = new URL(editUrl, window.location.origin);
                    parsed.searchParams.delete('token');
                    parsed.searchParams.delete('timestamp');
                    safeUrl = parsed.pathname + parsed.search;
                }
                out.push({
                    Index: ++index,
                    Title: title,
                    Time: timeEl ? timeEl.textContent.trim().replace(/\\s+/g, ' ') : '',
                    id,
                    status: id ? 'draft' : null,
                    created_at: platformTime,
                    updated_at: platformTime,
                    url: safeUrl,
                    text_preview: text.slice(0, 240),
                });
                if (out.length >= ${kwargs.limit}) break;
            }
            return out;
        })()`);
        return Array.isArray(drafts) ? drafts : [];
    },
});
