# Print the first Bash block under the selected Markdown heading.
index($0, "## ") == 1 { selected = index($0, "## " heading) == 1 }
selected && /^```bash$/ { block = 1; next }
block && /^```$/ { done = 1; exit }
block { print }
END { if (!done) exit 1 }
