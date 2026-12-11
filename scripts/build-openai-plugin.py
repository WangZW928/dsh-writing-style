#!/usr/bin/env python3
"""Sync the portable plugin from the curated DSH rules and verify the bundle."""
import argparse
import json
import re
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'openai-plugin'
SKILL = Path('skills/personal-writing-style/SKILL.md')
MARKETPLACE = ROOT / '.agents/plugins/marketplace.json'
TASKS = ('draft', 'revise', 'review', 'feedback')
GENRES = ('work-summary', 'conference-report', 'technical-note', 'numerical-development', 'personal-narrative')
STATIC = (Path('plugin.json'), Path('NOTICE.txt'), SKILL)
SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def core_rules():
    text = (ROOT / 'profiles/core.md').read_text(encoding='utf-8')
    lines = text.splitlines(keepends=True)
    for prefix, replacement in (
        ('按需加载一个主文体：', '按技能入口的索引选读一个主文体。文体不明确时使用共同规则，不叠加所有文体，也不强套固定开场或总结。\n'),
        ('事实边界优先于风格：', None),
    ):
        matches = [index for index, line in enumerate(lines) if line.startswith(prefix)]
        check(len(matches) == 1, f'Core rule changed: {prefix}')
        index = matches[0]
        if replacement is None:
            old = '规则是否需要变化，交由 writing-style-feedback 提出待确认草案。'
            check(old in lines[index], 'Feedback routing in core changed')
            replacement = lines[index].replace(old, '需要调整风格规则时，按规则反馈任务提出待确认草案。')
        lines[index] = replacement
    return ''.join(lines)


def workflow(task):
    text = (ROOT / f'skills/{task}.md').read_text(encoding='utf-8')
    header, sep, body = text.partition('\n\n---\n\n')
    first, paragraph_break, rest = body.partition('\n\n')
    check(sep and paragraph_break and '提示 host' in first and header.startswith('# '), f'Unexpected workflow format: {task}')
    extra = '按读者和用途审查，不套用其他文体的结构。\n\n' if task == 'review' else ''
    if task == 'revise':
        extra = '先确定修订范围、读者和输出格式，按默认的最小必要改动处理。\n\n'
    return f'{header.splitlines()[0]}\n\n{extra}{rest}'


def genre_rules(genre):
    text = (ROOT / f'profiles/genres/{genre}.md').read_text(encoding='utf-8')
    text, count = re.subn(r'^_对应 skill：[^\n]*_$', '_文体参考；与共同写作规则一起使用。_', text, flags=re.M)
    check(count == 1, f'Unexpected genre header: {genre}')
    return text


def generated_files():
    refs = SKILL.parent / 'references'
    outputs = {
        Path('LICENSE'): (ROOT / 'LICENSE').read_bytes(),
        refs / 'core.md': core_rules().encode('utf-8'),
        refs / 'readability.md': (ROOT / 'profiles/readability.md').read_bytes(),
    }
    outputs.update({refs / f'task-{task}.md': workflow(task).encode('utf-8') for task in TASKS})
    outputs.update({refs / f'genre-{genre}.md': genre_rules(genre).encode('utf-8') for genre in GENRES})
    return outputs


def validate(generated):
    expected = set(STATIC) | generated.keys()
    check(not PLUGIN.is_symlink(), 'Plugin root must be a real directory')
    paths = list(PLUGIN.rglob('*'))
    check(not any(p.is_symlink() for p in paths), 'Plugin must not include symlinks')
    actual = {p.relative_to(PLUGIN) for p in paths if not p.is_dir()}
    check(actual == expected, f'Missing files {expected - actual}; unexpected files {actual - expected}')
    check(all((PLUGIN / path).is_file() for path in actual), 'Plugin includes non-regular files')
    for path, content in generated.items():
        check((PLUGIN / path).read_bytes() == content, f'Stale generated reference: {path}')
    plugin = json.loads((PLUGIN / 'plugin.json').read_text(encoding='utf-8'))
    market = json.loads(MARKETPLACE.read_text(encoding='utf-8'))
    extensions = plugin['extensions']['com.openai']
    check(set(extensions) == {'interface'}, 'This bundle should contain skills only')
    check(plugin['$schema'] == SCHEMA and plugin['name'] == 'wangzw-writing-style', 'Unexpected plugin identity')
    check(len(market['plugins']) == 1, 'Expected one marketplace entry')
    entry, = market['plugins']
    check(entry['name'] == plugin['name'] and entry['source'] == {'source': 'local', 'path': './openai-plugin'}, 'Invalid marketplace plugin target')
    skill = (PLUGIN / SKILL).read_text(encoding='utf-8')
    front, meta, body = skill.split('---', 2)
    check(not front and re.search(r'^name: personal-writing-style$', meta, re.M), 'Missing or incorrect skill name')
    description = re.search(r'^description: (.+)$', meta, re.M)
    check(description and 0 < len(description[1]) <= 1024, 'Missing or oversized description')
    links = re.findall(r'\]\((references/[^)]+)\)', body)
    ref_files = {p.relative_to(SKILL.parent).as_posix() for p in generated if p != Path('LICENSE')}
    check(len(links) == len(ref_files) and set(links) == ref_files, 'Skill must link every bundled reference exactly once')
    return sorted(actual)


def pack(paths, destination):
    dest = destination.resolve()
    check(not dest.is_relative_to(PLUGIN.resolve()), 'Write the ZIP outside the plugin directory')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(dest, 'w') as archive:
        for path in paths:
            member = ZipInfo(PurePosixPath(path).as_posix())
            member.external_attr = 0o100644 << 16
            archive.writestr(member, (PLUGIN / path).read_bytes(), compress_type=ZIP_DEFLATED)
    print(f'Plugin ZIP: {dest}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sync', action='store_true', help='Regenerate bundled rule references and license')
    parser.add_argument('--zip', type=Path, help='Export the validated bundle as a ZIP outside the plugin directory')
    args = parser.parse_args()
    try:
        outputs = generated_files()
        if args.sync:
            for path, content in outputs.items():
                dest = PLUGIN / path
                check(not any(p.is_symlink() for p in (dest, *dest.parents) if p.is_relative_to(PLUGIN)), f'Refusing to sync symlink: {dest}')
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
        paths = validate(outputs)
        print(f'OpenAI plugin OK: 1 skill, {len(outputs) - 1} references, {len(paths)} regular files')
        if args.zip:
            pack(paths, args.zip)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'Plugin check failed: {error}\n')


if __name__ == '__main__':
    main()
