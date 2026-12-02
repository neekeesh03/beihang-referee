import json, os
key = json.load(open('key_DO_NOT_SHOW_SCORER.json'))
WW = r'D:\AutoResearch\30_Agents_Apps\referee-blind-tests'
papers = {'P1': 'P1_paper2agent', 'P2': 'P2_elife_letters', 'P3': 'P3_elife_preprints', 'P4': 'P4_elife_pursuit'}
t = open('tools/reviewer_prompt.md', encoding='utf-8').read()
J = os.path.join
BS = chr(92)
for p, folder in papers.items():
    for ver, lab in key[p].items():
        out, ck = J(WW, 'runs', p, lab), J(WW, 'checkouts', ver)
        s = (t.replace('{PAPER}', J(WW, 'papers', folder, 'manuscript.txt'))
              .replace('{CHECKOUT_POSIX}', ck.replace(BS, '/')).replace('{OUT_POSIX}', out.replace(BS, '/'))
              .replace('{CHECKOUT}', ck).replace('{OUT}', out))
        open(J('runs', p, lab, 'INSTRUCTIONS.md'), 'w', encoding='utf-8').write(s)
tt = open('tools/truth_prompt.md', encoding='utf-8').read()
for p in ['P3', 'P4']:
    s = tt.replace('{REVIEWS}', J(WW, 'truth', p + '_reviews.txt')).replace('{OUT}', J(WW, 'truth', p + '_truth.md')).replace('{PID}', p)
    open(J('tools', 'truth_%s.md' % p), 'w', encoding='utf-8').write(s)
print('ok')
