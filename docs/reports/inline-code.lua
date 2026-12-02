-- Работает с AST: fenced/indented CodeBlock не проходит через обработчик inline Code.
local escapes = {
  ['\\'] = '\\textbackslash{}', ['{'] = '\\{', ['}'] = '\\}', ['_'] = '\\_',
  ['%'] = '\\%', ['&'] = '\\&', ['#'] = '\\#', ['$'] = '\\$',
  ['^'] = '\\textasciicircum{}', ['~'] = '\\textasciitilde{}'
}

function Code(element)
  if not FORMAT:match('latex') then return nil end
  local parts = {}
  local count = 0
  for _, codepoint in utf8.codes(element.text) do
    local character = utf8.char(codepoint)
    count = count + 1
    parts[#parts + 1] = escapes[character] or character
    if count % 12 == 0 or character:match('[_./-]') then
      parts[#parts + 1] = '\\allowbreak{}'
    end
  end
  return pandoc.RawInline('latex', '\\texttt{' .. table.concat(parts) .. '}')
end

-- Относительная ссылка из включённого RecSys Markdown должна работать и вне его каталога.
function Link(element)
  if element.target == 'onetrans.md' then
    element.target = 'https://github.com/SlavikJunior/recsys-ecommerce/blob/' ..
      'f42896123c484e4cf00e4e4fda8543f9b19b5c3d/docs/block2/onetrans.md'
  end
  return element
end
