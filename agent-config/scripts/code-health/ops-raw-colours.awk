# Raw colours in Console source: hex colours, rgb()/rgba()/hsl()/hsla() literals and Tailwind palette
# classes. A CSS custom property definition (--name: value) defines a token and is not counted; comment lines
# are not counted. Prints "<file>:<line>: <literal>". BSD and busybox awk: no {m,n} intervals.
function hexrun(s,   i, c) { for (i = 1; i <= length(s); i++) { c = substr(s, i, 1); if (c !~ /[0-9A-Fa-f]/) break } return i - 1 }
FNR == 1 { inblock = 0 }
{
  line = $0
  if (inblock) { if (line ~ /\*\//) { sub(/^.*\*\//, "", line); inblock = 0 } else next }
  if (line ~ /^[ \t]*(\/\/|\*)/) next
  if (line ~ /^[ \t]*\/\*/) { if (line !~ /\*\//) { inblock = 1 }; next }
  if (line ~ /^[ \t]*--[A-Za-z0-9_-]+[ \t]*:/) next
  rest = line
  while ((p = index(rest, "#")) > 0) {
    tail = substr(rest, p + 1); n = hexrun(tail); after = substr(tail, n + 1, 1)
    if ((n == 3 || n == 4 || n == 6 || n == 8) && after !~ /[A-Za-z0-9_-]/) print FILENAME ":" FNR ": #" substr(tail, 1, n)
    rest = tail
  }
  rest = line
  while (match(rest, /(rgba?|hsla?)\( *[0-9]/)) { print FILENAME ":" FNR ": " substr(rest, RSTART, RLENGTH); rest = substr(rest, RSTART + RLENGTH) }
  rest = line
  while (match(rest, /(text|bg|border|from|to|via|ring|fill|stroke|outline|decoration|accent|caret|divide|placeholder)-(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9][0-9][0-9]?/)) { print FILENAME ":" FNR ": " substr(rest, RSTART, RLENGTH); rest = substr(rest, RSTART + RLENGTH) }
}
