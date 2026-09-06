import { AuthRequiredError, EmptyResultError } from '@jackwener/opencli/errors';
import { cli, Strategy } from '@jackwener/opencli/registry';

const DOMAIN = 'mp.weixin.qq.com';

export const statsCommand = cli({
    site: 'weixin',
    name: 'stats',
    access: 'read',
    description: '按已确认平台标识只读读取微信公众号内容统计',
    domain: DOMAIN,
    strategy: Strategy.COOKIE,
    browser: true,
    navigateBefore: false,
    args: [{ name: 'id', type: 'string', required: true, help: '已发送内容 appmsgid' }],
    columns: ['id', 'views', 'clicks', 'likes', 'comments', 'shares', 'saves', 'collects', 'follows', 'observed_at'],
    func: async (page, kwargs) => {
        await page.goto('https://mp.weixin.qq.com/');
        await page.wait(3);
        const token = await page.evaluate(`(window.location.href.match(/token=(\\d+)/)||[])[1]`);
        if (!token) throw new AuthRequiredError(DOMAIN, '公众号内容统计需要已登录的 mp.weixin.qq.com 会话');
        await page.goto(`https://mp.weixin.qq.com/misc/appmsganalysis?action=detail&msgid=${encodeURIComponent(kwargs.id)}&token=${token}&lang=zh_CN`);
        await page.wait(5);
        const result = await page.evaluate(`(() => {
            const body = document.body ? document.body.innerText : '';
            const scripts = Array.from(document.scripts || []).map(item => item.textContent || '').join('\n');
            const source = body + '\n' + scripts;
            const numberFor = (keys, labels) => {
                for (const key of keys) {
                    const match = source.match(new RegExp('["\\']?' + key + '["\\']?\\s*[:=]\\s*["\\']?([0-9,]+)', 'i'));
                    if (match) return Number(match[1].replace(/,/g, ''));
                }
                for (const label of labels) {
                    const match = body.match(new RegExp(label + '\\s*([0-9,]+)'));
                    if (match) return Number(match[1].replace(/,/g, ''));
                }
                return null;
            };
            return {
                id: null,
                views: numberFor(['int_page_read_count', 'read_count'], ['阅读次数', '阅读量']),
                clicks: numberFor(['click_count'], ['点击次数']),
                likes: numberFor(['like_count', 'old_like_num'], ['点赞次数', '点赞量']),
                comments: numberFor(['comment_count'], ['留言次数', '评论数']),
                shares: numberFor(['share_count'], ['分享次数', '转发次数']),
                saves: numberFor(['add_to_fav_count', 'save_count'], ['收藏次数']),
                collects: numberFor(['add_to_fav_count', 'collect_count'], ['收藏次数']),
                follows: numberFor(['add_to_int_page_read_user', 'follow_count'], ['关注人数', '新增关注']),
                observed_at: new Date().toISOString(),
            };
        })()`);
        result.id = String(kwargs.id);
        const counters = ['views', 'clicks', 'likes', 'comments', 'shares', 'saves', 'collects', 'follows'];
        if (!counters.some(key => Number.isFinite(result[key]))) {
            throw new EmptyResultError('weixin stats', 'The Official Account statistics page has no recognized counters for this appmsgid yet');
        }
        return [result];
    },
});
