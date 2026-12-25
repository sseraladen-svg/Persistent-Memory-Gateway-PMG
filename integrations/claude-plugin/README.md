# Claude plugin (experimental, not confirmed working)

A plugin that starts `pmg mcp` and adds an instruction telling Claude when to look up and save memory.

1. Install PMG (`pip install -e ".[mcp]"`) and run `where.exe pmg` (Windows) or `which pmg` (macOS/Linux).
2. If the app cannot find `pmg`, replace `"pmg"` in `.mcp.json` with the full path (on Windows, double each backslash).
3. Zip the contents of this folder (so `.mcp.json` is at the top of the zip) and upload it in Claude: Explore, Plugins, Add, Upload plugin.

Status: on a free Claude plan the upload succeeded and `pmg` was listed under "Local MCP servers", but chats reported
no PMG tools. The cause was not confirmed. The same server runs correctly from a terminal (`pmg mcp`).
