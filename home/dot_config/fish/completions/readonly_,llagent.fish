complete -c ',llagent' -l model -x -a 'qwen3.8-27b qwen3.8-27b-uncensored nemotron-3.5' -d 'Local model id'
complete -c ',llagent' -l thinking -x -a 'off minimal low medium high xhigh max' -d 'Thinking level'
complete -c ',llagent' -l continue -s c -d 'Continue the most recent session'
complete -c ',llagent' -l resume -s r -d 'Pick a session to resume'
