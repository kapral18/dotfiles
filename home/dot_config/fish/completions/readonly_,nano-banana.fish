complete -c ,nano-banana -s h -l help -d "Show help" -f
complete -c ,nano-banana -l version -d "Show version" -f
complete -c ,nano-banana -s o -l output -d "Output file path" -r
complete -c ,nano-banana -s i -l input -d "Local reference or edit image" -r -F
complete -c ,nano-banana -s a -l aspect-ratio -d "Aspect ratio requested in the prompt" -x -a "1:1 2:3 3:2 3:4 4:3 4:5 5:4 9:16 16:9 21:9"
complete -c ,nano-banana -s s -l size -d "Resolution requested in the prompt" -x -a "1K 2K 4K"
