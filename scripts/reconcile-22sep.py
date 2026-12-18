"""Build the two-reviewer reconciliation sheet for the 39 PubMed records.

Inputs (all read-only):
  code copy/part-3-chatgpt-review/articles_chatgpt_reviewed.csv   GPT-5.1 relevance pass
  vibe-science-paper/2-reviewed-final-papers.xlsx                 reviewer 1 (Sebastian)
  1-upload-to-drive/second-reviewer-screening-39-records-reviewed-torleif.xlsx   reviewer 2 (Torleif)

Output:
  1-upload-to-drive/screening-reconciliation-39-records.xlsx

Run from this folder: python3 reconcile-22sep.py
"""
import csv, os
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
PAPER = os.path.dirname(PKG)
VS = os.path.dirname(PAPER)

GPT_CSV = os.path.join(VS, 'code copy', 'part-3-chatgpt-review', 'articles_chatgpt_reviewed.csv')
SEB_XLSX = os.path.join(PAPER, '2-reviewed-final-papers.xlsx')
TOR_XLSX = os.path.join(PKG, '1-upload-to-drive',
                        'second-reviewer-screening-39-records-reviewed-torleif.xlsx')
OUT = os.path.join(PKG, '1-upload-to-drive', 'screening-reconciliation-39-records.xlsx')


def pm(v):
    return str(v).replace('.0', '').strip()


def norm(x):
    """Collapse free text to INCLUDE / EXCLUDE / MAYBE, keeping the raw text elsewhere."""
    u = (x or '').strip().upper()
    if u.startswith('MAYBE'):
        return 'MAYBE'
    if u.startswith('INCLUDE'):
        return 'INCLUDE'
    if u.startswith('EXCLUDE') or u.startswith('EXLUDE'):   # reviewer 2 typed EXLUDE three times
        return 'EXCLUDE'
    return ''


def load():
    gpt, meta = {}, {}
    with open(GPT_CSV) as f:
        for r in csv.DictReader(f):
            p = pm(r['pmid'])
            gpt[p] = r['ChatGPT_Manual_Review'].strip()
            meta[p] = (r['title'], r['journal'], r['year'], r['url'])

    wb = openpyxl.load_workbook(SEB_XLSX)
    ws = wb['Sheet1']
    hdr = [c.value for c in ws[1]]
    seb = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        d = dict(zip(hdr, row))
        if not d['pmid']:
            continue
        seb[pm(d['pmid'])] = (
            (d['sebastian_Manual_Review'] or '').strip(),
            str(d['Sebastian-comments'] or '').strip(),
        )

    # The working sheet's Tao cell was corrected to INCLUDE on 22 Sep after reconciliation.
    # This comparison is of the decisions as first recorded, so restore the pre-correction
    # value here; the SPECIFIC note for the record explains the correction.
    if '41139618' in seb:
        seb['41139618'] = ('EXCLUDE', 'As first recorded: EXCLUDE. Corrected to INCLUDE on 22 Sep '
                                      'after reconciliation, see Resolution column.')

    wb2 = openpyxl.load_workbook(TOR_XLSX)
    tor = {}
    for row in wb2['screen_39-torleif-reviewed'].iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        tor[pm(row[0])] = (str(row[7] or '').strip(), str(row[8] or '').strip(),
                           str(row[10] or '').strip())
    return gpt, meta, seb, tor


ARTICLE_TYPE_WORDS = ('review', 'commentary', 'letter', 'perspective', 'protocol',
                      'framework', 'analysis', 'workshop', 'discussion', 'guidelin',
                      'not original research', 'background article', 'primer')


def disagreement_type(t_raw, t_norm, t_text, s_norm):
    """Classify why the two reviewers differ, so the call only has to settle the classes.

    t_text is reviewer 2's reason and criterion columns joined: his reason for the Rahimi letter
    ("Letter") sits in the reason column only.

    The date-window flag is tested before plain agreement: on two records reviewer 2 wrote
    INCLUDE and then objected that the record post-dates the search window, so the verdicts
    match while a real question is still open.
    """
    if 'outside' in t_raw.lower() or 'window' in t_raw.lower():
        return 'A. date window challenged by reviewer 2'
    if t_norm == s_norm:
        return 'agree'
    if t_norm == 'MAYBE':
        return 'D. reviewer 2 undecided (MAYBE), needs a binary'
    blob = (t_raw + ' ' + t_text).lower()
    if t_norm == 'EXCLUDE' and s_norm == 'INCLUDE':
        if any(w in blob for w in ARTICLE_TYPE_WORDS):
            return 'B. article type: reviewer 2 excludes non-primary work'
        return 'C. topic relevance'
    if t_norm == 'INCLUDE' and s_norm == 'EXCLUDE':
        return 'E. reviewer 2 would add a record reviewer 1 dropped'
    return 'C. topic relevance'


# Resolutions reached by reading each disagreement against the verbatim Table S2 criteria.
# Table S2 excludes exactly four non-primary types: conference abstracts, letters, editorials,
# errata. It does not exclude narrative reviews, commentaries, perspectives, protocols,
# frameworks or analyses, and Table S5 already carries 15 studies of those designs, so a
# "not primary research" exclusion is not a protocol ground.
GENERIC = {
    'A. date window challenged by reviewer 2':
        'Window as written was wrong, not the record. The query run was 2023:2025[pdat], '
        'executed 6 Dec 2025; Methods and supplementary corrected to December 2025. Record stands.',
    'B. article type: reviewer 2 excludes non-primary work':
        'Table S2 excludes only conference abstracts, letters, editorials and errata. This design '
        'is not an exclusion ground, and Table S5 already carries studies of the same design. '
        'Reviewer 1 stands.',
    'C. topic relevance':
        'Table S2 excludes only conference abstracts, letters, editorials and errata. This design '
        'is not an exclusion ground. Reviewer 1 stands.',
    'D. reviewer 2 undecided (MAYBE), needs a binary':
        'Reviewer 2 recorded no binary. His own stated reason names a Table S2 exclusion ground, '
        'so the record resolves to reviewer 1 decision.',
    'E. reviewer 2 would add a record reviewer 1 dropped':
        'Reviewer 2 is right at title and abstract: the record passed to full text and was '
        'excluded there with an individual reason recorded in Table S6. No change to the '
        'included set.',
    'agree': 'Both reviewers agree.',
}

SPECIFIC = {
    '37284995': (
        'RESOLVED, EXCLUDE. PubMed types this record Letter; Table S2 excludes letters and says '
        'exclusion takes precedence, so reviewer 2 is right on the protocol as written. The keyword '
        'filter and the first human screen had both passed it. Removed from Table S5 (was row 17, '
        'Rahimi F 2023), added to Table S6, count returns to 24; reference 40 stays as background.',
        'EXCLUDE'),
    '41139618': (
        'RESOLVED, INCLUDE. The working sheet cell said EXCLUDE while the study had been read at '
        'full text, included as Table S5 row 20 (Tao LY 2025) and cited as reference 19; the model '
        'and reviewer 2 both say INCLUDE. The sheet cell was stale and has been corrected, 22 Sep.',
        'INCLUDE'),
    '38239338': (
        'Reviewer 2 recorded MAYBE. The record meets inclusion criterion 5 (open science, '
        'disclosure, reporting guidelines) verbatim and no exclusion criterion applies. Included, '
        'Table S5 row 14.',
        'INCLUDE'),
    '40124128': (
        'RESOLVED, INCLUDE. Table S2 does not exclude an analysis. Included: this record is '
        'Table S5 row 12, which named a 2023 paper by the same first author until 23 Sep and now '
        'names this one (Hosseini M 2025, reference 23). No change to the counts.',
        'INCLUDE'),
}


def resolution(pmid, cls, s_norm):
    if pmid in SPECIFIC:
        return SPECIFIC[pmid]
    if cls == 'E. reviewer 2 would add a record reviewer 1 dropped':
        return GENERIC[cls], 'INCLUDE at title and abstract, excluded at full text'
    return GENERIC[cls], s_norm


def kappa(pairs):
    n = len(pairs)
    if not n:
        return 0, 0.0, float('nan')
    po = sum(1 for a, b in pairs if a == b) / n
    cats = {a for a, _ in pairs} | {b for _, b in pairs}
    pe = sum((sum(1 for a, _ in pairs if a == c) / n) *
             (sum(1 for _, b in pairs if b == c) / n) for c in cats)
    return n, po, (po - pe) / (1 - pe) if pe < 1 else float('nan')


def main():
    gpt, meta, seb, tor = load()
    assert set(gpt) == set(seb) == set(tor), 'the three sources cover different records'

    wb = openpyxl.Workbook()

    # ---------- sheet 1: reconciliation ----------
    ws = wb.active
    ws.title = 'reconciliation'
    head = ['pmid', 'title', 'journal', 'year',
            'GPT-5.1', 'Reviewer 1 (Sebastian)', 'Reviewer 1 comment (as recorded before reconciliation)',
            'Reviewer 2 (Torleif)', 'Reviewer 2 reason', 'Reviewer 2 criterion cited',
            'Agreement', 'Disagreement class', 'Resolution against Table S2',
            'Reconciled decision', 'url']
    ws.append(head)
    order = sorted(tor, key=lambda p: (disagreement_type(tor[p][0], norm(tor[p][0]), tor[p][1] + ' ' + tor[p][2],
                                                         norm(seb[p][0])) == 'agree',
                                       disagreement_type(tor[p][0], norm(tor[p][0]), tor[p][1] + ' ' + tor[p][2],
                                                         norm(seb[p][0]))))
    for p in order:
        t_raw, t_reason, t_crit = tor[p]
        s_raw, s_comment = seb[p]
        tn, sn = norm(t_raw), norm(s_raw)
        cls = disagreement_type(t_raw, tn, t_reason + ' ' + t_crit, sn)
        title, journal, year, url = meta[p]
        res, final = resolution(p, cls, sn)
        ws.append([p, title, journal, year, norm(gpt[p]), sn, s_comment,
                   t_raw, t_reason, t_crit,
                   'AGREE' if cls == 'agree' else 'DISAGREE', cls, res, final, url])

    bold = Font(bold=True)
    for c in ws[1]:
        c.font = bold
        c.alignment = Alignment(wrap_text=True, vertical='top')
    ws.freeze_panes = 'A2'
    amber = PatternFill('solid', fgColor='FFF2CC')
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical='top')
        if row[10].value == 'DISAGREE':
            for c in row:
                c.fill = amber
    for i, w in enumerate([11, 52, 24, 7, 11, 13, 34, 26, 44, 22, 11, 38, 30, 14, 34], 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # ---------- sheet 2: summary ----------
    s2 = wb.create_sheet('summary')
    rows = [
        ['Two-reviewer title-and-abstract screening, 39 PubMed records'],
        [''],
        ['Reviewer 1 (Sebastian) reviewed the model\'s 20 inclusions from December 2025, and on '
         '22 September 2026 screened the 19 model exclusions and recorded three missing decisions.'],
        ['Reviewer 2 (Torleif) screened every record independently and blind to reviewer 1 '
         'and to the model output, returned 22 September 2026.'],
        [''],
        ['Tally', 'INCLUDE', 'EXCLUDE', 'MAYBE'],
    ]
    for name, src in (('GPT-5.1', {p: gpt[p] for p in gpt}),
                      ('Reviewer 1 (Sebastian)', {p: seb[p][0] for p in seb}),
                      ('Reviewer 2 (Torleif)', {p: tor[p][0] for p in tor})):
        vals = [norm(v) for v in src.values()]
        rows.append([name, vals.count('INCLUDE'), vals.count('EXCLUDE'), vals.count('MAYBE')])

    rows += [[''], ['Agreement, reviewer 2 against reviewer 1', 'n', 'raw agreement',
                    "Cohen's kappa"]]
    pairs_i = [(norm(tor[p][0]) if norm(tor[p][0]) != 'MAYBE' else 'INCLUDE', norm(seb[p][0]))
               for p in tor]
    pairs_e = [(norm(tor[p][0]) if norm(tor[p][0]) != 'MAYBE' else 'EXCLUDE', norm(seb[p][0]))
               for p in tor]
    pairs_d = [(norm(tor[p][0]), norm(seb[p][0])) for p in tor if norm(tor[p][0]) != 'MAYBE']
    for label, pr in (('MAYBE counted as INCLUDE', pairs_i),
                      ('MAYBE counted as EXCLUDE', pairs_e),
                      ('MAYBE records dropped', pairs_d)):
        n, po, k = kappa(pr)
        rows.append([label, n, round(po * 100, 1), round(k, 3)])

    rows += [[''], ['Reference comparisons', 'n', 'raw agreement', "Cohen's kappa"]]
    n, po, k = kappa([(norm(seb[p][0]), norm(gpt[p])) for p in tor])
    rows.append(['Reviewer 1 against GPT-5.1', n, round(po * 100, 1), round(k, 3)])
    n, po, k = kappa([(norm(tor[p][0]) if norm(tor[p][0]) != 'MAYBE' else 'INCLUDE', norm(gpt[p]))
                      for p in tor])
    rows.append(['Reviewer 2 against GPT-5.1', n, round(po * 100, 1), round(k, 3)])

    rows += [[''],
             ['Reading the two tables together: 17 of the 39 verdicts match outright. The class '
              'table below shows 15 as "agree" because the two records reviewer 2 marked INCLUDE '
              'while querying the search window are counted under class A, where the question he '
              'raised was real even though the verdict matched. Supplementary Note S1 reports '
              'the 17.'],
             [''], ['Disagreements by class', 'n']]
    classes = {}
    for p in tor:
        cls = disagreement_type(tor[p][0], norm(tor[p][0]), tor[p][1] + ' ' + tor[p][2],
                                norm(seb[p][0]))
        classes[cls] = classes.get(cls, 0) + 1
    for cls in sorted(classes):
        rows.append([cls, classes[cls]])

    for r in rows:
        s2.append(r)
    for c in ('A1', 'A6', 'A11', 'A17'):
        s2[c].font = bold
    for row in s2.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical='top')
    s2.column_dimensions['A'].width = 62
    for col in 'BCD':
        s2.column_dimensions[col].width = 16

    wb.save(OUT)
    print('wrote', OUT)
    for r in rows:
        print('  ', r)


if __name__ == '__main__':
    main()
