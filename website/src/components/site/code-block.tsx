import { Fragment } from 'react'

type Lang = 'yaml' | 'python'

const PY_KEYWORDS = /\b(from|import|open|print|read|False|True|None)\b/

/** Tiny line-based highlighter; enough for the two snippets on this page. */
function highlightLine(line: string, lang: Lang, key: number) {
  if (lang === 'python' && line.trimStart().startsWith('#')) {
    return <span key={key} className="text-[#8f8778]">{line}</span>
  }
  const parts = line.split(/("[^"]*"|\b\d+(?:\.\d+)?\b)/g)
  return (
    <Fragment key={key}>
      {parts.map((part, i) => {
        if (/^".*"$/.test(part)) return <span key={i} className="text-[#9fd3b0]">{part}</span>
        if (/^\d/.test(part)) return <span key={i} className="text-[#e8b866]">{part}</span>
        if (lang === 'yaml') {
          const m = part.match(/^(\s*-?\s*)([A-Za-z]+)(:)(.*)$/)
          if (m)
            return (
              <Fragment key={i}>
                {m[1]}
                <span className="text-[#e7a48f]">{m[2]}</span>
                {m[3]}
                {m[4]}
              </Fragment>
            )
          return <Fragment key={i}>{part}</Fragment>
        }
        return (
          <Fragment key={i}>
            {part.split(new RegExp(`(${PY_KEYWORDS.source})`, 'g')).map((w, j) =>
              PY_KEYWORDS.test(w) && w.length > 0 ? (
                <span key={j} className="text-[#e7a48f]">{w}</span>
              ) : (
                <Fragment key={j}>{w}</Fragment>
              ),
            )}
          </Fragment>
        )
      })}
    </Fragment>
  )
}

export function CodeBlock({ code, lang }: { code: string; lang: Lang }) {
  const lines = code.split('\n')
  return (
    <pre className="overflow-x-auto p-5 text-[12.5px] leading-[1.7] text-[#ece7dd]">
      <code>
        {lines.map((line, i) => (
          <span key={i} className="grid grid-cols-[2rem_1fr]">
            <span aria-hidden className="text-[#5f584e] select-none">{i + 1}</span>
            <span>{highlightLine(line, lang, i)}</span>
          </span>
        ))}
      </code>
    </pre>
  )
}
