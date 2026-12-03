-- Pandoc filter: write math in GitHub's robust syntax.
-- Inline math becomes $`...`$ and display math becomes a ```math block, so underscores, asterisks and
-- escaped dollar signs inside formulas are never read as Markdown.
function Math(el)
  if el.mathtype == "InlineMath" then
    return pandoc.RawInline("gfm", "$`" .. el.text .. "`$")
  end
  local body = el.text:gsub("^%s+", ""):gsub("%s+$", "")
  return pandoc.RawInline("gfm", "\n\n```math\n" .. body .. "\n```\n\n")
end
