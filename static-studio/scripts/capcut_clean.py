"""Clear CapCut's projects off the disk: the /clear-capcut command (commands/clear-capcut.md).

Goes:
- every project folder in CapCut's projects folder, with everything inside it (timelines, backups, covers, the media
  CapCut copied in), and the projects in CapCut's own recycle bin;
- their lines in CapCut's project list (root_meta_info.json, and CapCut's own .bak of it), so CapCut lists nothing
  that is gone, and old copies of that list (root_meta_info.json.before-...);
- what CapCut made from the projects' media outside their folders: the proxies (Cache/agencycache), the waveforms,
  the frame thumbnails, the import cache and the preview renders.

Stays:
- the template every new project is cloned from, with its line in the list: each pipeline's config.json names it
  (capcut.template_draft), and so does the CapCut connector's CAPCUT_TEMPLATE_DRAFT when it is set here;
- every exported video: a run's deliverables, CapCut's own Videos folder, and CapCut's smart-crop renders
  (Cache/SmartCrop, named like exports). A project folder holding a video file over 100 MB is kept and named: what
  CapCut copies into a project is small, so a file that size is most likely an export saved there;
- CapCut itself: the app, its effects, fonts, images, settings and logs.

It lists by default and deletes only with --delete. It refuses to delete while CapCut runs (a project open in CapCut
is written back to the disk, and the list CapCut holds would be saved over this one) or when it cannot tell, and when
no config names a template (it would not know which project to keep). The owner asked for it on 2026-12-01, with no
need to confirm: running the command is the go-ahead.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLAUDE_HOME = HERE.parents[1]                  # scripts -> static-studio -> the installation (~/.claude)

PROJECT_LIST = 'root_meta_info.json'           # CapCut's list of its projects; CapCut keeps a .bak of it beside it
RECYCLE_BIN = '.recycle_bin'                   # CapCut's own bin: a project deleted in CapCut keeps its files here
CACHES = ('agencycache', 'audioWave', 'frameThumbnail', 'importcache3', 'prerender', 'segmentPrerenderCache')
VIDEO_SUFFIXES = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.mxf'}
LARGE_VIDEO_BYTES = 100 * 1024 * 1024          # a video this big inside a project is most likely an export saved there
PROCESS = 'CapCut.exe'
NEVER_TOUCHED = ["exported videos: the runs' deliverables and CapCut's own Videos folder",
                 "Cache/SmartCrop: CapCut's smart-crop renders, named like exports",
                 "CapCut itself: the app, its effects, fonts, images, settings and logs"]


def default_user_data() -> Path:
    return Path(os.environ.get('LOCALAPPDATA', '')) / 'CapCut' / 'User Data'


def default_drafts() -> Path:
    """The projects folder the pipeline itself uses (CAPCUT_DRAFTS_DIR, the config's capcut.drafts_dir, else CapCut's)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import capcut_tools
    return Path(capcut_tools._capcut_store())


def template_names(claude_dir=CLAUDE_HOME, env=None) -> list:
    """Every project a pipeline clones from: capcut.template_draft in each pipeline's config.json, and the CapCut
    connector's CAPCUT_TEMPLATE_DRAFT when it is set here."""
    env = os.environ if env is None else env
    names = set()
    for cfg in sorted(Path(claude_dir).glob('*/config.json')):
        try:
            c = json.loads(cfg.read_text(encoding='utf-8-sig')).get('capcut') or {}
        except (OSError, ValueError, AttributeError):
            continue
        t = c.get('template_draft') if isinstance(c, dict) else None
        if isinstance(t, str) and t.strip():
            names.add(t.strip())
    t = str(env.get('CAPCUT_TEMPLATE_DRAFT') or '').strip()
    if t:
        names.add(t)
    return sorted(names)


def capcut_running():
    """True or False; None when it cannot be told (then nothing is deleted)."""
    if os.name != 'nt':
        return None
    try:
        out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {PROCESS}', '/NH', '/FO', 'CSV'],
                             capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return PROCESS.lower() in (out or '').lower()


def human(n) -> str:
    n = float(n or 0)
    return f'{n / 1024 ** 3:.1f} GB' if n >= 1024 ** 3 else f'{n / 1024 ** 2:.0f} MB'


def norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def long_path(p) -> str:
    """Windows' long-path form, so a deep timeline file never stops a delete."""
    s = os.path.abspath(str(p))
    if os.name == 'nt' and not s.startswith('\\\\'):
        s = '\\\\?\\' + s
    return s


def size_of(p) -> int:
    """Bytes in a file or a folder: what deleting it frees."""
    p = Path(p)
    try:
        if p.is_symlink() or p.is_file():
            return p.lstat().st_size
    except OSError:
        return 0
    total = 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def large_videos(folder) -> list:
    """Video files over LARGE_VIDEO_BYTES in a project folder: most likely exports saved there."""
    found = []
    for root, _dirs, files in os.walk(folder):
        for f in files:
            if Path(f).suffix.lower() in VIDEO_SUFFIXES:
                fp = os.path.join(root, f)
                try:
                    if os.lstat(fp).st_size > LARGE_VIDEO_BYTES:
                        found.append(fp)
                except OSError:
                    pass
    return found


def plan(drafts, user_data, templates) -> dict:
    """What would go and what stays, measured; nothing is changed."""
    drafts, user_data = Path(drafts), Path(user_data)
    keep = set(templates)
    p = {'templates': [], 'templates_missing': [], 'projects': [], 'kept_holding_video': [], 'recycle_bin': [],
         'old_lists': [], 'caches': []}
    for t in sorted(keep):
        (p['templates'] if (drafts / t).is_dir() else p['templates_missing']).append(t)

    def project(folder, into):
        vids = large_videos(folder)
        if vids:
            p['kept_holding_video'].append({'project': folder.name, 'videos': vids})
        else:
            p[into].append({'path': str(folder), 'bytes': size_of(folder)})

    for e in sorted(drafts.iterdir(), key=lambda x: x.name.lower()):
        if e.is_dir():
            if not e.name.startswith('.') and e.name not in keep:
                project(e, 'projects')
        elif e.name.startswith(PROJECT_LIST + '.') and e.name != PROJECT_LIST + '.bak':
            p['old_lists'].append({'path': str(e), 'bytes': size_of(e)})
    bin_ = drafts / RECYCLE_BIN
    if bin_.is_dir():
        for e in sorted(bin_.iterdir(), key=lambda x: x.name.lower()):
            if e.is_dir():
                project(e, 'recycle_bin')
    for name in CACHES:
        d = user_data / 'Cache' / name
        if d.is_dir():
            p['caches'].append({'path': str(d), 'items': sum(1 for _ in d.iterdir()), 'bytes': size_of(d)})
    return p


def entry_folder(entry, base):
    """The folder a line of CapCut's project list points at, or None when it names none."""
    fp = str(entry.get('draft_fold_path') or '').strip()
    if fp and Path(fp).is_absolute():
        return Path(fp)
    name = Path(fp.replace('\\', '/')).name if fp else str(entry.get('draft_name') or '').strip()
    return Path(base) / name if name else None


def project_list(path, going=(), write=False):
    """Keep the lines of a CapCut project list whose folder is still there (and is not about to go); everything else
    in the file stays as CapCut left it. Returns {file, before, after}, or None when there is no such file."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        raw = path.read_bytes()
        d = json.loads(raw.decode('utf-8-sig'))
    except (OSError, ValueError) as e:
        return {'file': str(path), 'note': f'could not be read ({e}): left as it is'}
    store = d.get('all_draft_store') if isinstance(d, dict) else None
    if not isinstance(store, list):
        return {'file': str(path), 'note': 'not a project list this script knows: left as it is'}
    gone = {norm(g) for g in going}

    def stays(e):
        f = entry_folder(e, path.parent) if isinstance(e, dict) else None
        return f is not None and f.is_dir() and norm(f) not in gone

    kept = [e for e in store if stays(e)]
    if write and len(kept) != len(store):
        d['all_draft_store'] = kept
        tmp = path.with_name(path.name + '.clear-capcut.tmp')
        tmp.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'')
                        + json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
        os.replace(tmp, path)
    return {'file': str(path), 'before': len(store), 'after': len(kept)}


def remove(path) -> list:
    """Delete a file or a folder; returns what could not be deleted (empty when it is gone)."""
    p = Path(path)
    errors = []

    def retry(func, fpath, _exc):          # a read-only file stops a delete on Windows: make it writable, try again
        try:
            os.chmod(fpath, stat.S_IWRITE)
            func(fpath)
        except OSError as e:
            errors.append(f'{fpath}: {e}')

    target = long_path(p)
    try:
        if p.is_dir() and not p.is_symlink():
            if sys.version_info >= (3, 12):
                shutil.rmtree(target, onexc=retry)
            else:
                shutil.rmtree(target, onerror=retry)
        elif p.exists() or p.is_symlink():
            try:
                os.remove(target)
            except PermissionError:
                os.chmod(target, stat.S_IWRITE)
                os.remove(target)
    except OSError as e:
        errors.append(f'{p}: {e}')
    if p.exists() and not errors:
        errors.append(f'{p}: still there')
    return errors


def clean(drafts, user_data, templates, delete=False, running=None):
    """List (delete=False) or delete what /clear-capcut clears. Returns (exit code, report)."""
    drafts, user_data = Path(drafts), Path(user_data)
    rep = {'mode': 'listed', 'drafts': str(drafts), 'cache': str(user_data / 'Cache')}
    if not templates:
        return 2, {**rep, 'mode': 'refused', 'why': 'no pipeline config names capcut.template_draft (and '
                   'CAPCUT_TEMPLATE_DRAFT is not set here): nothing says which project every new one is cloned '
                   'from, so nothing was deleted'}
    if not drafts.is_dir():
        return 2, {**rep, 'mode': 'refused', 'why': f'there is no CapCut projects folder at {drafts}'}
    p = plan(drafts, user_data, templates)
    lists = [drafts / PROJECT_LIST, drafts / (PROJECT_LIST + '.bak'), drafts / RECYCLE_BIN / PROJECT_LIST]
    rep.update(kept={'templates': p['templates'], 'templates_missing': p['templates_missing'],
                     'holding_a_large_video': p['kept_holding_video'], 'never_touched': NEVER_TOUCHED},
               projects={'count': len(p['projects']), 'bytes': sum(x['bytes'] for x in p['projects']),
                         'names': [Path(x['path']).name for x in p['projects']]},
               recycle_bin={'count': len(p['recycle_bin']), 'bytes': sum(x['bytes'] for x in p['recycle_bin'])},
               old_lists=[Path(x['path']).name for x in p['old_lists']],
               caches={Path(x['path']).name: {'items': x['items'], 'bytes': x['bytes']} for x in p['caches']})
    going = [x['path'] for x in p['projects'] + p['recycle_bin']]
    total = sum(x['bytes'] for x in p['projects'] + p['recycle_bin'] + p['old_lists'] + p['caches'])
    if not delete:
        rep['project_list'] = [r for r in (project_list(f, going) for f in lists) if r]
        rep.update(would_free_bytes=total, would_free=human(total))
        return 0, rep
    now = (running or capcut_running)()
    if now is None:
        return 2, {**rep, 'mode': 'refused', 'why': 'could not tell whether CapCut is running, so nothing was deleted'}
    if now:
        return 2, {**rep, 'mode': 'refused', 'why': 'CapCut is running: close it and run this again (a project open '
                   'in it would be written back); nothing was deleted'}
    errors, freed = [], 0
    for x in p['projects'] + p['recycle_bin'] + p['old_lists']:
        errors += remove(x['path'])
        freed += x['bytes'] - (size_of(x['path']) if Path(x['path']).exists() else 0)
    for x in p['caches']:
        for child in sorted(Path(x['path']).iterdir()):
            errors += remove(child)
        freed += x['bytes'] - size_of(x['path'])
    rep['project_list'] = [r for r in (project_list(f, write=True) for f in lists) if r]
    rep.update(mode='deleted', freed_bytes=freed, freed=human(freed), errors=errors[:20], errors_count=len(errors))
    return (1 if errors else 0), rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Clear CapCut's projects off the disk (/clear-capcut): it lists what "
                                             "would go, and deletes it with --delete.")
    ap.add_argument('--delete', action='store_true', help='delete; without it, only list what would go')
    ap.add_argument('--user-data', help="CapCut's 'User Data' folder (default: %%LOCALAPPDATA%%/CapCut/User Data)")
    ap.add_argument('--drafts', help="CapCut's projects folder (default: the one the pipeline uses; with --user-data, "
                                     "its Projects/com.lveditor.draft)")
    ap.add_argument('--claude-dir', help='the installation whose */config.json name the templates (default: this one)')
    a = ap.parse_args(argv)
    user_data = Path(a.user_data) if a.user_data else default_user_data()
    if a.drafts:
        drafts = Path(a.drafts)
    elif a.user_data:
        drafts = user_data / 'Projects' / 'com.lveditor.draft'
    else:
        drafts = default_drafts()
    code, rep = clean(drafts, user_data, template_names(Path(a.claude_dir) if a.claude_dir else CLAUDE_HOME),
                      delete=a.delete)
    try:
        sys.stdout.reconfigure(errors='backslashreplace')
    except (AttributeError, ValueError):
        pass
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return code


if __name__ == '__main__':
    sys.exit(main())
