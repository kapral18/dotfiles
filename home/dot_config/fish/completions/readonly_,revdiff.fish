complete -c ,revdiff -f -a "(git for-each-ref --format='%(refname:short)' refs/heads refs/remotes refs/tags 2>/dev/null)" -d "Git ref"
complete -c ,revdiff -l staged -d "Review staged changes"
complete -c ,revdiff -l untracked -d "Include untracked files"
complete -c ,revdiff -s h -l help -d "Show help message"
