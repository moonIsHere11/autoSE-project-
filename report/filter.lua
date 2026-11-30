-- Pandoc Lua filter for the two-column PDF build.
--  * Figure -> figure / figure* with the vector PDF twin of a PNG
--  * Table  -> table / table* built from tabular + p columns (longtable cannot be used in twocolumn)
--  * "Figure N:" / "Table N:" prefixes in captions are stripped (LaTeX numbers floats itself)
--  * Keywords paragraph inserted after the abstract; References set small with hanging indent

local function tex(blocks_or_inlines)
  local doc
  if blocks_or_inlines[1] and pandoc.utils.type(blocks_or_inlines[1]) == 'Inline' then
    doc = pandoc.Pandoc({pandoc.Plain(blocks_or_inlines)})
  else
    doc = pandoc.Pandoc(blocks_or_inlines)
  end
  local out = pandoc.write(doc, 'latex')
  out = out:gsub('^%s+', ''):gsub('%s+$', '')
  return out
end

local function strip_label(s, what)
  return (s:gsub('^' .. what .. '%s+%d+%s*[:.]%s*', ''))
end

local function caption_tex(long, what)
  return strip_label(tex(long), what)
end

function Figure(fig)
  local img
  fig.content:walk{Image = function(i) img = i end}
  if not img then return nil end
  local src = img.src:gsub('%.png$', '.pdf')
  local wide = img.classes:includes('wide')
  local env = wide and 'figure*' or 'figure'
  local w = wide and '\\textwidth' or '\\columnwidth'
  local cap = caption_tex(fig.caption.long, 'Figure')
  local s = string.format('\\begin{%s}[t]\n\\centering\n\\includegraphics[width=%s]{%s}\n\\caption{%s}\n\\end{%s}',
    env, w, src, cap, env)
  return pandoc.RawBlock('latex', s)
end

local function cell_text(cell)
  return pandoc.utils.stringify(cell.contents)
end

local function longest_word(str)
  local m = 0
  for w in str:gmatch('%S+') do if #w > m then m = #w end end
  return m
end

function Table(tbl)
  local head = tbl.head.rows[1]
  local ncol = #head.cells
  local rows = {}
  for _, b in ipairs(tbl.bodies) do
    for _, r in ipairs(b.body) do rows[#rows + 1] = r end
  end
  local raw_cap = pandoc.utils.stringify(tbl.caption.long)
  local wide = ncol >= 6 or raw_cap:find('[wide]', 1, true) ~= nil or tbl.classes:includes('wide')
  local lw = wide and 510 or 245 -- approximate line width in pt
  -- column weights from content length, with a floor so the longest word always fits
  local wts, minf = {}, {}
  for c = 1, ncol do
    local sum, n, lwd = 0, 0, 0
    for _, r in ipairs(rows) do
      local t = cell_text(r.cells[c])
      sum = sum + #t; n = n + 1
      local w = longest_word(t)
      if w > lwd then lwd = w end
    end
    local ht = cell_text(head.cells[c])
    local hw = longest_word(ht)
    if hw > lwd then lwd = hw end
    local avg = n > 0 and sum / n or 0
    wts[c] = math.max(5, math.min(avg, 70), #ht * 0.5)
    minf[c] = (lwd * 4.0 + 9) / lw
  end
  -- water-filling: columns below their floor are pinned, the rest share what remains
  local fr, fixed = {}, {}
  for _ = 1, ncol + 1 do
    local free_total, fixed_total = 0, 0
    for c = 1, ncol do
      if fixed[c] then fixed_total = fixed_total + fixed[c] else free_total = free_total + wts[c] end
    end
    local changed = false
    if free_total > 0 then
      for c = 1, ncol do
        if not fixed[c] then
          local f = wts[c] / free_total * (1 - fixed_total)
          if f < minf[c] then fixed[c] = minf[c]; changed = true end
        end
      end
    end
    if not changed then
      for c = 1, ncol do
        fr[c] = fixed[c] or (free_total > 0 and wts[c] / free_total * (1 - fixed_total) or 0)
      end
      break
    end
  end
  local tot = 0
  for c = 1, ncol do fr[c] = fr[c] or minf[c]; tot = tot + fr[c] end
  for c = 1, ncol do fr[c] = fr[c] / tot end

  local cols = {}
  for c = 1, ncol do
    cols[c] = string.format('>{\\raggedright\\arraybackslash}p{\\dimexpr %.4f\\linewidth-2\\tabcolsep\\relax}', fr[c])
  end
  local function row_tex(r)
    local cells = {}
    for c = 1, ncol do cells[c] = tex(r.cells[c].contents) end
    return table.concat(cells, ' & ') .. ' \\\\'
  end
  local lines = {}
  lines[#lines + 1] = '\\footnotesize'
  lines[#lines + 1] = '\\begin{tabular}{' .. table.concat(cols, '') .. '}'
  lines[#lines + 1] = '\\toprule'
  local hc = {}
  for c = 1, ncol do hc[c] = '\\textbf{' .. tex(head.cells[c].contents) .. '}' end
  lines[#lines + 1] = table.concat(hc, ' & ') .. ' \\\\'
  lines[#lines + 1] = '\\midrule'
  for _, r in ipairs(rows) do lines[#lines + 1] = row_tex(r) end
  lines[#lines + 1] = '\\bottomrule'
  lines[#lines + 1] = '\\end{tabular}'
  local cap = caption_tex(tbl.caption.long, 'Table')
  cap = cap:gsub('%s*{%[}wide{%]}', '')
  local env = wide and 'table*' or 'table'
  local place = wide and '!t' or '!htb'
  local s = string.format('\\begin{%s}[%s]\n\\caption{%s}\n\\centering\n%s\n\\end{%s}',
    env, place, cap, table.concat(lines, '\n'), env)
  return pandoc.RawBlock('latex', s)
end

function Pandoc(doc)
  local blocks = doc.blocks
  local out = {}
  local kw = doc.meta.keywords and pandoc.utils.stringify(doc.meta.keywords) or nil
  local in_refs = false
  local inserted_kw = false
  local headers_seen = 0
  for _, b in ipairs(blocks) do
    local handled = false
    if b.t == 'Header' and b.level == 1 then
      headers_seen = headers_seen + 1
      if kw and not inserted_kw and headers_seen == 2 then
        out[#out + 1] = pandoc.RawBlock('latex', '\\par\\smallskip\\noindent{\\sffamily\\bfseries Keywords: }' ..
          kw:gsub('&', '\\&') .. '\\par')
        inserted_kw = true
      end
      if pandoc.utils.stringify(b.content):find('References') then
        in_refs = true
        out[#out + 1] = b
        out[#out + 1] = pandoc.RawBlock('latex',
          '\\begingroup\\footnotesize\\setlength{\\parindent}{0pt}\\setlength{\\leftskip}{1.4em}\\setlength{\\parskip}{1.5pt}')
        handled = true
      end
    end
    if not handled then
      if in_refs and b.t == 'Para' then
        local inl = {pandoc.RawInline('latex', '\\hspace{-1.4em}')}
        for _, x in ipairs(b.content) do inl[#inl + 1] = x end
        out[#out + 1] = pandoc.Para(inl)
      else
        out[#out + 1] = b
      end
    end
  end
  if in_refs then out[#out + 1] = pandoc.RawBlock('latex', '\\endgroup') end
  doc.blocks = out
  return doc
end
