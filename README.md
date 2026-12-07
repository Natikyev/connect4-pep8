# connect4-pep8

Python ilə yazılmış **Connect 4** oyunu. Repozitoriyada oyunun iki versiyası var: orijinal kod və PEP 8 standartına uyğun yenidən yazılmış (refaktor edilmiş) kod. Git tarixçəsi köhnə koddan təmiz koda gedən yolu göstərir.

## Oyun haqqında

- 6 sətir x 7 sütunlu lövhə, iki oyunçu: Qırmızı və Sarı.
- Qalib gəlmək üçün üfüqi, şaquli və ya diaqonal istiqamətdə ardıcıl 4 disk düzmək lazımdır.
- Rejimlər: iki nəfərlik oyun, kompüterə qarşı asan, orta və çətin səviyyə.
- Çətin səviyyədə kompüter alfa-beta budaması olan minimax alqoritmindən istifadə edir.
- İki interfeys var: qrafik (`tkinter`) və terminal.

## Necə işə salmalı

Python 3.8 və ya daha yeni versiya lazımdır. Əlavə kitabxana quraşdırmaq lazım deyil.

```
python connect4.py            # qrafik interfeys (tkinter)
python connect4.py --cli      # terminal rejimi
python connect4.py --test     # vahid testlər
python connect4.py --bench    # budama və dərinlik ölçüləri
```

`tkinter` quraşdırılmayıbsa, `--cli` rejimindən istifadə edin. Terminal rejimində oyundan çıxmaq üçün `q` yazın.

Orijinal versiyanı işə salmaq üçün:

```
python connect4_original.py
```

## Fayllar

| Fayl | Məzmun |
|---|---|
| `connect4_original.py` | Orijinal kod, dəyişdirilməyib |
| `connect4.py` | Refaktor edilmiş, PEP 8-ə uyğun kod |
| `lint_before.txt` | Orijinal faylın `flake8` nəticəsi (63 problem) |
| `lint_after.txt` | Refaktor edilmiş faylın `flake8` nəticəsi (0 problem) |
| `REFLECTION.md` | PEP 8 tapşırığı üzrə refleksiya |
| `.gitignore` | Git-in izləməyəcəyi fayllar |

## Linteri yoxlamaq

```
pip install flake8
flake8 connect4_original.py
flake8 connect4.py
```

## Nəticə

| | Problem sayı |
|---|---|
| `connect4_original.py` | 63 (W291: 29, E501: 26, E303: 8) |
| `connect4.py` | 0 |
