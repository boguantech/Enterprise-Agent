import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

const components: Components = {
  h1: ({ children }) => <h3 className="mb-2 mt-3 text-base font-bold text-slate-900 first:mt-0">{children}</h3>,
  h2: ({ children }) => <h4 className="mb-2 mt-3 text-sm font-bold text-slate-900 first:mt-0">{children}</h4>,
  h3: ({ children }) => <h5 className="mb-1 mt-2 text-sm font-semibold text-slate-900 first:mt-0">{children}</h5>,
  p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
  ol: ({ children }) => <ol className="mb-2 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
  li: ({ children }) => <li className="pl-1">{children}</li>,
  blockquote: ({ children }) => <blockquote className="my-2 border-l-2 border-slate-300 pl-3 text-slate-600">{children}</blockquote>,
  hr: () => <hr className="my-3 border-slate-200" />,
  a: ({ children, href }) => (
    <a href={href} target="_blank" rel="noreferrer" className="font-medium text-blue-700 underline decoration-blue-300 underline-offset-2 hover:text-blue-800">
      {children}
    </a>
  ),
  code: ({ children, className }) => <code className={`rounded bg-slate-200/80 px-1 py-0.5 text-[0.9em] ${className ?? ""}`}>{children}</code>,
  pre: ({ children }) => <pre className="my-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs leading-5 text-slate-100 last:mb-0 [&>code]:block [&>code]:bg-transparent [&>code]:p-0">{children}</pre>,
  table: ({ children }) => (
    <div className="my-2 overflow-x-auto last:mb-0">
      <table className="min-w-full border-collapse text-left text-xs">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-slate-200/70">{children}</thead>,
  th: ({ children }) => <th className="border border-slate-300 px-2 py-1.5 font-semibold">{children}</th>,
  td: ({ children }) => <td className="border border-slate-200 px-2 py-1.5 align-top">{children}</td>,
  input: ({ checked, ...props }) => <input {...props} checked={checked ?? false} readOnly disabled className="mr-1 align-[-1px]" />,
};

export function MarkdownMessage({ content }: { content: string }) {
  return (
    <div className="break-words leading-6 [&>p:last-child]:mb-0">
      <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml components={components}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
