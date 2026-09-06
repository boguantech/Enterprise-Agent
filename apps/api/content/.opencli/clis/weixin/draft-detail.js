import { AuthRequiredError, EmptyResultError } from '@jackwener/opencli/errors';
import { cli, Strategy } from '@jackwener/opencli/registry';

const DOMAIN = 'mp.weixin.qq.com';

export const draftDetailCommand = cli({
    site: 'weixin',
    name: 'draft-detail',
    access: 'read',
    description: '按平台标识只读确认微信公众号草稿详情',
    domain: DOMAIN,
    strategy: Strategy.COOKIE,
    browser: true,
    navigateBefore: false,
    args: [
        { name: 'id', type: 'string', required: true, help: '草稿 appmsgid' },
        { name: 'timeout', type: 'int', required: false, default: 60, help: 'Max seconds for the overall command' },
    ],
    columns: ['id', 'Title', 'status', 'url', 'checked_at'],
    func: async (page, kwargs) => {
        await page.goto('https://mp.weixin.qq.com/');
        await page.wait(3);
        const token = await page.evaluate(`(window.location.href.match(/token=(\\d+)/)||[])[1]`);
        if (!token) throw new AuthRequiredError(DOMAIN, '公众号草稿详情需要已登录的 mp.weixin.qq.com 会话');
        const url = `https://mp.weixin.qq.com/cgi-bin/appmsg?t=media/appmsg_edit&action=edit&type=77&appmsgid=${encodeURIComponent(kwargs.id)}&token=${token}&lang=zh_CN`;
        await page.goto(url);
        await page.wait(4);
        const detail = await page.evaluate(`(() => {
            const href = window.location.href;
            const match = href.match(/(?:appmsgid|appMsgId)=([0-9]+)/i);
            const titleEl = document.querySelector('#title, input[name=title], textarea[name=title], .js_title, [class*=title] input');
            const title = titleEl ? String(titleEl.value || titleEl.textContent || '').trim() : '';
            const editor = document.querySelector('#js_editor, [contenteditable=true], .edui-editor, .weui-desktop-form');
            const safeUrl = new URL(href);
            safeUrl.searchParams.delete('token');
            safeUrl.searchParams.delete('timestamp');
            return {
                id: match ? match[1] : null,
                Title: title || null,
                status: editor ? 'draft' : null,
                url: safeUrl.toString(),
                checked_at: new Date().toISOString(),
                platform_confirmed: Boolean(editor && match),
            };
        })()`);
        if (!detail || detail.id !== String(kwargs.id) || detail.status !== 'draft') {
            throw new EmptyResultError('weixin draft-detail', 'The edit view did not confirm the requested appmsgid as a draft');
        }
        detail.platform_evidence_refs = [`platform://weixin/draft-detail/${detail.id}`];
        return [detail];
    },
});
