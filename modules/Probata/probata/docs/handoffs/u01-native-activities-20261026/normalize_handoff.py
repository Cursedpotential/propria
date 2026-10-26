from pathlib import Path
p=Path('modules/Probata/probata/docs/handoffs/HANDOFF-2026-10-26-U01-native-activities.md')
s=p.read_text(encoding='utf-8');lines=s.splitlines();lines[2]='Byline: Codex / GPT-6 / 2026-10-26. Implemented in the existing U01 worktree; parent chat `01a13a49-2627-7e40-809e-7d71d43177b6` remains sole integrator/release writer.';p.write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
