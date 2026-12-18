-- Where a task was ticked: the sink's name (e.g. 'obsidian'), 'cli', later 'tui'.
ALTER TABLE tasks ADD COLUMN completed_via TEXT;
