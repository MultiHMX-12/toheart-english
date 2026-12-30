"""honorifics.py - restore the honorifics the English translation dropped, using the Japanese.

Used by merge_scripts.py on every scene. Both scripts are split into the same text blocks (*N
labels). For each rule (Japanese "name + honorific" -> English name), the Japanese block is
counted separately inside dialogue (「」『』) and in narration; the same number of bare
occurrences of the English name in the English block (inside "..." / outside) get the suffix,
first come first served. Nothing is added when the English block has no bare occurrence, so
lines the translators reworded are left alone (they are listed in the report as "missing").
"""
import re, unicodedata, collections

RULES = [
    (r'葵ちゃん', r'Aoi', 'Aoi-chan'),
    (r'琴音ちゃん', r'Kotone', 'Kotone-chan'),
    (r'理緒ちゃん', r'Rio', 'Rio-chan'),
    (r'志保ちゃん', r'Shiho', 'Shiho-chan'),
    (r'志保様', r'Shiho', 'Shiho-sama'),
    (r'雅史ちゃん', r'Masashi', 'Masashi-chan'),
    (r'あかりちゃん', r'Akari', 'Akari-chan'),
    (r'綾香さん', r'Ayaka', 'Ayaka-san'),
    (r'好恵さん', r'Yoshie', 'Yoshie-san'),
    (r'坂下先輩', r'Sakashita|Yoshie', 'Sakashita-senpai'),
    (r'保科さん', r'Hoshina|Tomoko', 'Hoshina-san'),
    (r'保科先輩', r'Hoshina|Tomoko', 'Hoshina-senpai'),
    (r'セリオさん', r'Serio', 'Serio-san'),
    (r'長岡さん', r'Nagaoka|Shiho', 'Nagaoka-san'),
    (r'長岡先輩', r'Nagaoka|Shiho', 'Nagaoka-senpai'),
    (r'神岸さん', r'Kamigishi|Akari', 'Kamigishi-san'),
    (r'神岸先輩', r'Kamigishi|Akari', 'Kamigishi-senpai'),
    (r'来栖川(?:先輩|センパイ)', r'Serika Kurusugawa|Kurusugawa|Serika', 'Kurusugawa-senpai'),
    (r'芹香(?:先輩|センパイ)', r'Serika Kurusugawa|Serika', 'Serika-senpai'),
    (r'来栖川さん', r'Kurusugawa|Serika|Ayaka', 'Kurusugawa-san'),
    (r'芹香さん', r'Lady Serika|Serika Kurusugawa|Serika', 'Serika-san'),
    (r'姫川さん', r'Himekawa|Kotone', 'Himekawa-san'),
    (r'宮内さん', r'Miyauchi|Lemmy', 'Miyauchi-san'),
    (r'雛山さん', r'Hinayama|Rio', 'Hinayama-san'),
    (r'松原さん', r'Matsubara|Aoi', 'Matsubara-san'),
    (r'マルチさん', r'Multi', 'Multi-san'),
    (r'レミィさん', r'Lemmy', 'Lemmy-san'),
    (r'佐藤(?:君|くん)', r'Sato|Masashi', 'Sato-kun'),
    (r'\{姓\}(?:くん|君)', r'\{D1\}|\{D8\}', '{D1}-kun'),
    (r'\{姓\}さん', r'\{D1\}|\{D8\}', '{D1}-san'),
    (r'\{姓\}(?:先輩|センパイ)', r'\{D1\}|\{D8\}', '{D1}-senpai'),
    (r'\{名\}さん', r'\{D8\}', '{D8}-san'),
    (r'\{名\}(?:くん|君)', r'\{D8\}', '{D8}-kun'),
    (r'\{あだ名\}', r'\{D8\}', '{DF}'),
    (r'委員長', r'Tomoko|Hoshina', 'Class Rep'),
    (r'(?<!芹香)お嬢様', r'Lady Serika|[Mm]ilady|[Yy]oung [Ll]ady', 'Ojou-sama'),
    (r'屋上', r'roof', 'rooftop'),
    (r'購買', r'(?<!school )store', 'school store'),
    (r'メイドロボ', r'(?<!maid )(?:robot|android)', 'maid robot'),
    (r'超能力者', r'psychic(?! (?:powers?|abilities))|ESP user', 'esper'),
    (r'超能力(?!者)', r'(?:psychic|supernatural|paranormal) (?:powers|abilities)|psychic power|superpowers', 'ESP'),
    (r'(?<![一-龥ぁ-んァ-ヶ}])(?:先輩|センパイ)', r'Serika|\{D1\}|\{D8\}', 'Senpai'),
    (r'先生|センセ(?!ー)', r'(?:Mr\.|Ms\.) ([A-Z][a-z]+)', r'\1-sensei'),
]
COMMON = {'you', 'your', 'me', 'my', 'it', 'is', 'the', 'and', 'to', 'of', 'in', 'on', 'be', 'so', 'do', 'he', 'she', 'we'}
PREV_NAME = re.compile(r'\b(?:Akari|Shiho|Serika|Tomoko|Lemmy|Aoi|Kotone|Rio|Ayaka|Masashi|Yoshie|Multi|Lady|Miss|dear|\{D8\}) $')
FURIGANA = re.compile(r'（[ぁ-んァ-ヶー]+）')
HONOR = r'(?:ちゃん|さん|くん|君|先輩|センパイ|様|さま|先生|お嬢様)'
NAME_CODE = [(r'SayNameD[1-6]', '{姓}'), (r'SayNameD[89A-D]', '{名}'), (r'SayName(?:DF|E[0-4])', '{あだ名}'),
             (r'SayName(?:E[6-9AB])', '{よみ}'), (r'SayName(?:E[DEF]|F[012])', '{カナ}')]


def blocks(lines):
    out, cur = {}, None
    for ln in lines:
        if ln.startswith('*'):
            cur = ln.strip(); out[cur] = []
        elif cur is not None:
            out[cur].append(ln)
    return out


def jp_text(lines):
    s = []
    for ln in lines:
        if ln.startswith('` '):
            s.append(ln[2:])
        else:
            for pat, tok in NAME_CODE:
                if re.match(pat, ln):
                    if not s or not s[-1].endswith(tok):
                        s.append(tok)
                    break
    return FURIGANA.sub('', ''.join(s))


def jp_logical_lines(lines):
    out, cur, cont = [], None, False
    for ln in lines:
        if ln.startswith('` '):
            if cur is not None and cont:
                cur += ln[2:]
            else:
                if cur is not None:
                    out.append(cur)
                cur = ln[2:]
            cont = False
        elif ln.startswith('CancelNewLine'):
            cont = True
        else:
            for pat, tok in NAME_CODE:
                if re.match(pat, ln):
                    if cur is None:
                        cur = tok
                    elif not cur.endswith(tok):
                        cur += tok
                    cont = True
                    break
    if cur is not None:
        out.append(cur)
    return [FURIGANA.sub('', x) for x in out]


def rule_counts(text):
    return {i: len(re.findall(r[0], text)) for i, r in enumerate(RULES) if re.search(r[0], text)}


def jp_counts(lines):
    s = []
    for ln in lines:
        if ln.startswith('` '):
            s.append(ln[2:])
        else:
            for pat, tok in NAME_CODE:
                if re.match(pat, ln):
                    if not s or not s[-1].endswith(tok):
                        s.append(tok)
                    break
    text = FURIGANA.sub('', ''.join(s))
    res = {}
    depth, segs = 0, [[], []]
    for ch in text:
        if ch in '「『':
            depth += 1
        segs[1 if depth else 0].append(ch)
        if ch in '」』':
            depth = max(0, depth - 1)
    narr, dia = ''.join(segs[0]), ''.join(segs[1])
    for i, (jp, en, sfx) in enumerate(RULES):
        d, n = len(re.findall(jp, dia)), len(re.findall(jp, narr))
        mixed = False
        base = re.sub(r'(?:\(\?:[^)]*\)|ちゃん|さん|くん|君|先輩|センパイ|様)$', '', jp)
        if base and base != jp and not base.startswith('(?'):
            bare = re.compile(base + r'(?!' + HONOR + ')')
            mixed = bool(bare.search(dia))
            if bare.search(narr):
                n = 0
        if d or n:
            res[i] = (d, n, mixed)
    return res


def restore(en_lines, jp_lines, log, sid=''):
    jb = blocks(jp_lines)
    eb, order, cur = {}, [], None
    for ln in en_lines:
        if ln.startswith('*'):
            cur = ln.strip(); order.append(cur); eb[cur] = []
        elif cur is not None:
            eb[cur].append(ln)
    head = []
    for ln in en_lines:
        if ln.startswith('*'):
            break
        head.append(ln)
    out = list(head)
    for label in order:
        lines = eb[label]
        jl = jb.get(label, [])
        utt_jp = re.findall(r'「([^」]*)」', jp_text(jl))
        n_en = sum(l[2:].count('"') for l in lines if l.startswith('` ')) // 2
        per_utt = [rule_counts(u) for u in utt_jp] if utt_jp and len(utt_jp) == n_en else None
        need = {i: [0 if (mixed and per_utt is None) else d, n]
                for i, (d, n, mixed) in jp_counts(jl).items()}
        jls = jp_logical_lines(jl)
        n_tl = sum(1 for l in lines if l.startswith('` '))
        per_line = [rule_counts(x) for x in jls] if jls and len(jls) == n_tl else None
        if per_line is not None:
            for c in per_line:
                for i in c:
                    need.setdefault(i, [0, 0])
        tl = -1
        lemmy = re.compile(r'(ネ[」！？。、…]|ネ$|ダヨ|デショ|アタシ|ヒロユキ|\{カナ\})')
        caps = [collections.Counter(w.lower() for w in re.findall(r'[A-Za-z]{2,}', unicodedata.normalize('NFKC', u))
                                    if w.lower() not in COMMON)
                if lemmy.search(u) else collections.Counter() for u in utt_jp] if per_utt is not None else None
        q = 0
        out.append(label)
        for ln in lines:
            if not ln.startswith('` ') or not need:
                out.append(ln); continue
            body = ln[2:]
            q_line = q
            tl += 1
            for i, cnt in need.items():
                jp, en, target = RULES[i]
                pat = re.compile(r'(?<![\w-])(?:(?:Mr\.|Ms\.) )?(?:' + en + r')(?![\w}-])(?! [A-Z][a-z])')

                def sub(m, cnt=cnt, target=target, i=i):
                    if PREV_NAME.search(m.string[:m.start()]):
                        return m.group(0)
                    qb = q_line + m.string[:m.start()].count('"')
                    inside = qb % 2 == 1
                    if per_line is not None:
                        left = per_line[tl].get(i, 0)
                        if not left:
                            return m.group(0)
                        per_line[tl][i] = left - 1
                        k = 0 if inside else 1
                        cnt[k] = max(0, cnt[k] - 1)
                        new = m.expand(target) if '\\1' in target else target
                        log['added'] += 1
                        log['by'][new] = log['by'].get(new, 0) + 1
                        return new
                    if inside and per_utt is not None:
                        u = qb // 2
                        left = per_utt[u].get(i, 0) if u < len(per_utt) else 0
                        if not left or cnt[0] <= 0:
                            return m.group(0)
                        per_utt[u][i] = left - 1
                    k = 0 if inside else 1
                    if cnt[k] > 0:
                        cnt[k] -= 1
                        new = m.expand(target) if '\\1' in target else target
                        log['added'] += 1
                        log['by'][new] = log['by'].get(new, 0) + 1
                        return new
                    return m.group(0)
                body = pat.sub(sub, body)
            body = body.replace('Ojou-sama Kurusugawa', 'Lady Serika Kurusugawa')
            if caps is not None and any(caps):
                parts = body.split('"')
                for k in range(len(parts)):
                    qb = q_line + k
                    u = qb // 2
                    if qb % 2 == 1 and u < len(caps) and caps[u]:
                        def up(m, words=caps[u]):
                            w = m.group(0)
                            if words[w.lower()] > 0 and not w.isupper():
                                words[w.lower()] -= 1
                                log['caps'] = log.get('caps', 0) + 1
                                return w.upper()
                            return w
                        parts[k] = re.sub(r"\b[A-Za-z]{2,}\b(?!')", up, parts[k])
                body = '"'.join(parts)
            q += body.count('"')
            out.append('` ' + body)
        for i, c in need.items():
            if sum(c):
                k = RULES[i][2]
                log.setdefault('missing', {})[k] = log.setdefault('missing', {}).get(k, 0) + sum(c)
    return out
