"""Sindhi alphabet aur text ki jaanch. Sirf warning deta hai, text kabhi nahi badalta."""
SINDHI_ALPHABET = [
    "\u0627", "\u0628", "\u067b", "\u0680", "\u062a", "\u067f", "\u067d", "\u067a", "\u062b",
    "\u067e", "\u062c", "\u0684", "\u062c\u06be", "\u0683", "\u0686", "\u0687", "\u062d", "\u062e",
    "\u062f", "\u068c", "\u068f", "\u068a", "\u068d", "\u0630", "\u0631", "\u0699", "\u0632",
    "\u0633", "\u0634", "\u0635", "\u0636", "\u0637", "\u0638", "\u0639", "\u063a", "\u0641",
    "\u06a6", "\u0642", "\u06aa", "\u06a9", "\u06af", "\u06b3", "\u06af\u06be", "\u06b1",
    "\u0644", "\u0645", "\u0646", "\u06bb", "\u0648", "\u06be", "\u0621", "\u064a",
]
# Aam Sindhi alfaz mein aate hain (aa, ya, ha, aur) lekin upar ki list mein nahi
EXTRA = "\u0622\u0626\u0647\u06fd"
ALLOWED = set("".join(SINDHI_ALPHABET)) | set(EXTRA)
# Urdu keyboard ke aam huroof aur unki Sindhi shakl (sirf mashwara)
HINTS = {0x06CC: 0x064A, 0x0649: 0x064A, 0x0643: 0x06AA, 0x0679: 0x067D,
         0x0688: 0x068A, 0x0691: 0x0699, 0x06C1: 0x0647}


def foreign_letters(text) -> dict:
    counts = {}
    for ch in str(text):
        o = ord(ch)
        if (0x600 <= o <= 0x6FF or 0x750 <= o <= 0x77F) and ch.isalpha() and ch not in ALLOWED and o != 0x640:
            counts[ch] = counts.get(ch, 0) + 1
    return counts


def check_warnings(text) -> list:
    out = []
    for ch, n in sorted(foreign_letters(text).items(), key=lambda kv: -kv[1]):
        hint = HINTS.get(ord(ch))
        msg = "Sindhi text mein '%s' (U+%04X) x%d mila, ye Sindhi alphabet ka nahi" % (ch, ord(ch), n)
        if hint:
            msg += " (shayad '%s' chahiye tha)" % chr(hint)
        out.append(msg + ". Urdu keyboard se likha ho to check karein. Text badla nahi gaya.")
    return out