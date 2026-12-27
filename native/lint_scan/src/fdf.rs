// The FDF definitions and lint rules of fdf_lint in Rust, the same as the Python.
use crate::util::{ascii_lower, ascii_upper};

const FRAME_TYPES: &[&[u8]] = &[
    b"BACKDROP", b"BASE", b"BUTTON", b"CHATDISPLAY", b"CHECKBOX", b"CONTROL", b"DIALOG", b"EDITBOX", b"FRAME",
    b"GLUEBUTTON", b"GLUECHECKBOX", b"GLUEEDITBOX", b"GLUEPOPUPMENU", b"GLUETEXTBUTTON", b"HIGHLIGHT", b"LISTBOX",
    b"LISTBOXITEM", b"LISTBUTTON", b"MENU", b"MESSAGE", b"MODEL", b"POPUPMENU", b"RADIOGROUP", b"SCROLL", b"SCROLLBAR",
    b"SIMPLEBUTTON", b"SIMPLECHECKBOX", b"SIMPLEFRAME", b"SIMPLEGRID", b"SIMPLEMESSAGEFRAME", b"SIMPLESTATUSBAR",
    b"SIMPLETOP", b"SLASHCHATBOX", b"SLIDER", b"SPRITE", b"STATUSBAR", b"TEXT", b"TEXTAREA", b"TEXTBUTTON", b"TIMERTEXT",
];

const KEYWORDS: &[&str] = &[
    "alpha", "alphamode", "anchor", "backdrop", "backdropbackground", "backdropbackgroundinsets",
    "backdropbackgroundsize", "backdropblendall", "backdropbottomfile", "backdropcornerfile", "backdropcornerflags",
    "backdropcornersize", "backdropedgefile", "backdrophalfsides", "backdropleftfile", "backdropmirrored",
    "backdroprightfile", "backdroptilebackground", "backdroptopfile", "backgroundart", "bartexture",
    "buttonpushedtextoffset", "buttontext", "chatdisplaybordersize", "chatdisplayeditbox", "chatdisplaylineheight",
    "chatdisplayscrollbar", "checkboxcheckhighlight", "checkboxdisabledcheckhighlight", "checked", "checkedtexture",
    "controlbackdrop", "controldisabledbackdrop", "controldisabledpushedbackdrop", "controlfocushighlight",
    "controlmouseoverhighlight", "controlpushedbackdrop", "controlshortcutkey", "controlstyle", "cursorsprite",
    "decoratefilenames", "dialogbackdrop", "dialogcancelbutton", "dialogokbutton", "disabledtext", "disabledtexture",
    "donotregistername", "editbordersize", "editcursorcolor", "edithighlightcolor", "edithighlightinitial",
    "editmaxchars", "editsetfocus", "edittext", "edittextcolor", "edittextframe", "edittextheight", "edittextoffset",
    "file", "font", "fontcharspacing", "fontcolor", "fontdisabledcolor", "fontflags", "fontheight",
    "fonthighlightcolor", "fontjustificationh", "fontjustificationoffset", "fontjustificationv", "fontshadowcolor",
    "fontshadowoffset", "frame", "framefont", "height", "highlightalphafile", "highlightalphamode", "highlightcolor",
    "highlightoutlineoffset", "highlighttext", "highlighttype", "id", "includefile", "layer", "layerstyle",
    "listboxborder", "listboxitem", "listboxitemheight", "listboxscrollbar", "listboxstyle", "menuborder", "menuitem",
    "menuitemheight", "menutexthighlightcolor", "named", "normaltext", "normaltexture", "popuparrowframe",
    "popupbuttoninset", "popupmenuframe", "popuptitleframe", "pushedtexture", "scrollbardecbuttonframe",
    "scrollbarincbuttonframe", "setallpoints", "setpoint", "sliderinitialvalue", "sliderlayouthorizontal",
    "sliderlayoutvertical", "slidermaxvalue", "sliderminvalue", "sliderstepsize", "sliderthumbbuttonframe",
    "spritecamera", "spritescale", "statusbarsprite", "string", "stringlist", "tabfocusdefault", "tabfocusnext",
    "tabfocuspush", "texcoord", "text", "textareainset", "textarealinegap", "textarealineheight", "textareamaxlines",
    "textareascrollbar", "textlength", "texture", "tooltip", "useactivecontext", "usebackdrop", "usehighlight", "width",
];

fn is_frame_type(v: &[u8]) -> bool {
    FRAME_TYPES.iter().any(|x| *x == v)
}

fn is_keyword(v: &[u8]) -> bool {
    KEYWORDS.iter().any(|x| x.as_bytes() == v)
}

fn is_block_keyword(v: &[u8]) -> bool {
    matches!(v, b"frame" | b"string" | b"texture" | b"layer" | b"stringlist")
}

fn is_action(v: &[u8]) -> bool {
    if v.is_empty() || !v[0].is_ascii_alphabetic() {
        return false;
    }
    if !v[1..].iter().all(|&c| c.is_ascii_alphanumeric() || c == b'_') {
        return false;
    }
    v.iter().any(|&c| c.is_ascii_lowercase())
}

fn unq(v: &[u8]) -> &[u8] {
    if v.len() >= 2 && v[0] == b'"' && v[v.len() - 1] == b'"' {
        &v[1..v.len() - 1]
    } else {
        v
    }
}

const K_PUNCT: u8 = 0;
const K_WORD: u8 = 1;
const K_STR: u8 = 2;

#[derive(Clone, Copy)]
struct Tok<'a> {
    kind: u8,
    val: &'a [u8],
    line: u32,
}

enum Event<'a> {
    Open {
        kw: Option<Tok<'a>>,
        args: Vec<Tok<'a>>,
    },
    Close {
        line: u32,
    },
    Action {
        kw: Tok<'a>,
        args: Vec<Tok<'a>>,
        #[allow(dead_code)]
        comma: bool,
    },
    Missing {
        tok: Tok<'a>,
    },
}

struct Lexer<'a> {
    s: &'a [u8],
    i: usize,
    line: u32,
}

impl<'a> Lexer<'a> {
    fn new(s: &'a [u8]) -> Self {
        Lexer { s, i: 0, line: 1 }
    }

    fn next(&mut self) -> Option<Tok<'a>> {
        let n = self.s.len();
        loop {
            if self.i >= n {
                return None;
            }
            let c = self.s[self.i];
            if c == b'\n' {
                self.line += 1;
                self.i += 1;
                continue;
            }
            if c == b' ' || c == b'\t' || c == b'\r' {
                self.i += 1;
                continue;
            }
            if c == 0xEF && self.i + 2 < n && self.s[self.i + 1] == 0xBB && self.s[self.i + 2] == 0xBF {
                self.i += 3;
                continue;
            }
            let d1 = if self.i + 1 < n { self.s[self.i + 1] } else { 0 };
            if c == b'/' && d1 == b'/' {
                let mut j = self.i;
                while j < n && self.s[j] != b'\n' {
                    j += 1;
                }
                self.i = j;
                continue;
            }
            if c == b'/' && d1 == b'*' {
                let mut j = self.i + 2;
                let mut end = n;
                while j + 1 < n {
                    if self.s[j] == b'*' && self.s[j + 1] == b'/' {
                        end = j + 2;
                        break;
                    }
                    j += 1;
                }
                let cnt = self.s[self.i..end].iter().filter(|&&b| b == b'\n').count() as u32;
                self.line += cnt;
                self.i = end;
                continue;
            }
            if c == b'"' {
                let start = self.i;
                let start_line = self.line;
                let mut j = self.i + 1;
                while j < n && !(self.s[j] == b'"' || self.s[j] == b'\r' || self.s[j] == b'\n') {
                    j += 1;
                }
                let closed = j < n && self.s[j] == b'"';
                if !closed {
                    if let Some(rel) = self.s[j..].iter().position(|&b| b == b'"') {
                        let k = j + rel;
                        let nls = self.s[j..k].iter().filter(|&&b| b == b'\n').count();
                        if nls <= 3 {
                            let tok = Tok { kind: K_STR, val: &self.s[start..k + 1], line: start_line };
                            let add = self.s[start..k].iter().filter(|&&b| b == b'\n').count() as u32;
                            self.line += add;
                            self.i = k + 1;
                            return Some(tok);
                        }
                    }
                }
                let end = j + if closed { 1 } else { 0 };
                let tok = Tok { kind: K_STR, val: &self.s[start..end], line: start_line };
                self.i = end;
                return Some(tok);
            }
            if c == b'{' || c == b'}' || c == b',' {
                let tok = Tok { kind: K_PUNCT, val: &self.s[self.i..self.i + 1], line: self.line };
                self.i += 1;
                return Some(tok);
            }
            let start = self.i;
            let mut j = self.i;
            while j < n && !matches!(self.s[j], b' ' | b'\t' | b'\r' | b'\n' | b'{' | b'}' | b',' | b'"') {
                j += 1;
            }
            let tok = Tok { kind: K_WORD, val: &self.s[start..j], line: self.line };
            self.i = j;
            return Some(tok);
        }
    }
}

fn walk_events<'a, F: FnMut(Event<'a>) -> Result<(), ()>>(s: &'a [u8], mut f: F) -> Result<(), ()> {
    let mut lex = Lexer::new(s);
    let mut cur: Option<(Tok<'a>, Vec<Tok<'a>>)> = None;
    let mut expect = true;
    while let Some(t) = lex.next() {
        if t.kind == K_WORD && expect && is_action(t.val) {
            if let Some((kw, args)) = cur.take() {
                f(Event::Action { kw, args, comma: true })?;
            }
            cur = Some((t, Vec::new()));
            expect = false;
            continue;
        }
        if t.kind == K_PUNCT {
            let c = t.val[0];
            if c == b',' {
                expect = true;
            } else if c == b'{' {
                let (kw, args) = match cur.take() {
                    Some((k, a)) => (Some(k), a),
                    None => (None, Vec::new()),
                };
                f(Event::Open { kw, args })?;
                expect = true;
            } else {
                if let Some((kw, args)) = cur.take() {
                    f(Event::Action { kw, args, comma: false })?;
                }
                f(Event::Close { line: t.line })?;
                expect = true;
            }
            continue;
        }
        if cur.is_none() {
            continue;
        }
        if t.kind == K_WORD && !expect && is_action(t.val) {
            let low = ascii_lower(t.val)?;
            if is_keyword(&low) {
                let (kw, args) = cur.take().unwrap();
                f(Event::Action { kw, args, comma: false })?;
                f(Event::Missing { tok: t })?;
                cur = Some((t, Vec::new()));
                continue;
            }
        }
        if let Some((_kw, args)) = cur.as_mut() {
            args.push(t);
        }
        expect = false;
    }
    if let Some((kw, args)) = cur.take() {
        f(Event::Action { kw, args, comma: false })?;
    }
    Ok(())
}

pub fn definitions(text: &[u8]) -> Result<Vec<Vec<u8>>, ()> {
    let mut names: Vec<Vec<u8>> = Vec::new();
    let mut depth: i64 = 0;
    walk_events(text, |ev| {
        match ev {
            Event::Open { kw, args } => {
                if depth == 0 {
                    if let Some(k) = kw {
                        let low = ascii_lower(k.val)?;
                        if low == b"frame" || low == b"string" || low == b"texture" {
                            let strs: Vec<&[u8]> = args.iter().filter(|t| t.kind == K_STR).map(|t| t.val).collect();
                            let pick = if low == b"frame" && strs.len() > 1 {
                                Some(strs[1])
                            } else {
                                strs.first().copied()
                            };
                            if let Some(p) = pick {
                                let nm = ascii_lower(unq(p))?;
                                if !names.iter().any(|x| x == &nm) {
                                    names.push(nm);
                                }
                            }
                        }
                    }
                }
                depth += 1;
            }
            Event::Close { .. } => {
                if depth > 0 {
                    depth -= 1;
                }
            }
            _ => {}
        }
        Ok(())
    })?;
    Ok(names)
}

pub struct Finding {
    pub code: &'static str,
    pub severity: &'static str,
    pub line: u32,
    pub text: Vec<u8>,
}

pub struct LintOut {
    pub findings: Vec<Finding>,
    pub includes: Vec<(u32, Vec<u8>)>,
    pub inherits: Vec<(u32, Vec<u8>, bool)>,
}

fn finding(out: &mut Vec<Finding>, code: &'static str, severity: &'static str, line: u32, text: Vec<u8>) {
    out.push(Finding { code, severity, line, text });
}

pub fn lint_text(text: &[u8]) -> Result<LintOut, ()> {
    let mut findings: Vec<Finding> = Vec::new();
    let mut includes: Vec<(u32, Vec<u8>)> = Vec::new();
    let mut inherits_raw: Vec<(u32, Vec<u8>)> = Vec::new();
    let mut mains: std::collections::HashMap<Vec<u8>, u32> = std::collections::HashMap::new();
    let mut stack: Vec<(Vec<u8>, Option<Vec<u8>>)> = Vec::new();

    fn in_list(stack: &[(Vec<u8>, Option<Vec<u8>>)]) -> bool {
        stack.iter().any(|s| s.0 == b"stringlist")
    }
    fn group_is_simple(v: &[u8]) -> bool {
        v.starts_with(b"SIMPLE")
    }

    walk_events(text, |ev| {
        match ev {
            Event::Close { line } => {
                if stack.is_empty() {
                    findings.push(Finding {
                        code: "fdf_braces",
                        severity: "warning",
                        line,
                        text: b"A `}` closes a block that was never opened.".to_vec(),
                    });
                } else {
                    stack.pop();
                }
            }
            Event::Missing { tok } => {
                if in_list(&stack) {
                    return Ok(());
                }
                let mut t = b"The action ".to_vec();
                t.extend_from_slice(tok.val);
                t.extend_from_slice(b" starts where an argument should be: the comma that ends the action before it is missing.");
                finding(&mut findings, "fdf_missing_comma", "warning", tok.line, t);
            }
            Event::Action { kw, args, .. } => {
                let key = ascii_lower(kw.val)?;
                let in_l = in_list(&stack);
                if in_l {
                    return Ok(());
                }
                if key == b"includefile" {
                    if let Some(a) = args.iter().find(|a| a.kind == K_STR) {
                        includes.push((kw.line, unq(a.val).to_vec()));
                    }
                    return Ok(());
                }
                if key == b"font" && !stack.is_empty() && stack.last().unwrap().1.as_deref() == Some(b"TEXT") {
                    finding(
                        &mut findings,
                        "fdf_text_font",
                        "warning",
                        kw.line,
                        b"A TEXT frame uses Font, the action of the String of a SIMPLE frame: the game closes when it loads the file. Write FrameFont \"<font>\", <size>, \"\", (with DecorateFileNames, for a string key like MasterFont).".to_vec(),
                    );
                }
                if !is_keyword(&key) {
                    let mut t = b"The action ".to_vec();
                    t.extend_from_slice(kw.val);
                    t.extend_from_slice(b" is not in the list of known fdf actions (a typo, or one the game knows and the list does not).");
                    finding(&mut findings, "fdf_keyword", "info", kw.line, t);
                }
            }
            Event::Open { kw, args } => {
                let in_l = in_list(&stack);
                let kwtok = match kw {
                    Some(k) => k,
                    None => {
                        stack.push((Vec::new(), None));
                        return Ok(());
                    }
                };
                let key = ascii_lower(kwtok.val)?;
                let line = kwtok.line;
                let strs: Vec<&[u8]> = args.iter().filter(|a| a.kind == K_STR).map(|a| a.val).collect();
                let mut ftype: Option<Vec<u8>> = None;
                if key == b"frame" && !args.is_empty() {
                    let raw = args[0].val;
                    if !raw.is_ascii() {
                        return Err(());
                    }
                    if args[0].kind != K_STR || !raw.ends_with(b"\"") || raw.len() < 2 {
                        let mut t = b"The type of the frame (".to_vec();
                        t.extend_from_slice(raw);
                        t.extend_from_slice(b") is not written in quotes.");
                        finding(&mut findings, "fdf_frame_type", "warning", line, t);
                    } else {
                        let inner = &raw[1..raw.len() - 1];
                        let up = ascii_upper(inner)?;
                        if inner != up.as_slice() {
                            let mut t = b"The frame type \"".to_vec();
                            t.extend_from_slice(inner);
                            t.extend_from_slice(b"\" is not in capitals (\"");
                            t.extend_from_slice(&up);
                            t.extend_from_slice(b"\" is what the game's own files write).");
                            finding(&mut findings, "fdf_frame_type", "info", line, t);
                            ftype = Some(up);
                        } else {
                            ftype = Some(inner.to_vec());
                        }
                        let ft = ftype.as_ref().unwrap();
                        if !is_frame_type(ft) {
                            let mut t = b"The frame type \"".to_vec();
                            t.extend_from_slice(ft);
                            t.extend_from_slice(b"\" is not one the game has.");
                            finding(&mut findings, "fdf_frame_type", "warning", line, t);
                        }
                        let outer = stack.iter().rev().find_map(|(_, t)| {
                            t.as_deref().filter(|x| !x.is_empty())
                        });
                        if let Some(outer) = outer {
                            if !ft.is_empty() && group_is_simple(ft) && !group_is_simple(outer) {
                                let mut t = b"The simple frame \"".to_vec();
                                t.extend_from_slice(ft);
                                t.extend_from_slice(b"\" is inside the frame type \"");
                                t.extend_from_slice(outer);
                                t.extend_from_slice(b"\": the two groups cannot be parent and child.");
                                finding(&mut findings, "fdf_hierarchy", "warning", line, t);
                            }
                        }
                    }
                } else if !is_block_keyword(&key) && !in_l {
                    let mut t = b"The action ".to_vec();
                    t.extend_from_slice(kwtok.val);
                    t.extend_from_slice(b" opens a block, which only Frame, String, Texture, Layer and StringList do.");
                    finding(&mut findings, "fdf_keyword", "info", line, t);
                }
                if stack.is_empty() && (key == b"frame" || key == b"string" || key == b"texture") {
                    let mname = if key == b"frame" {
                        if strs.len() > 1 {
                            Some(unq(strs[1]))
                        } else {
                            None
                        }
                    } else if !strs.is_empty() {
                        Some(unq(strs[0]))
                    } else {
                        None
                    };
                    if let Some(mname) = mname {
                        let k = ascii_lower(mname)?;
                        if let Some(&first) = mains.get(&k) {
                            let mut t = b"Two frames named \"".to_vec();
                            t.extend_from_slice(mname);
                            t.extend_from_slice(b"\" are defined in this file (the first at line ");
                            t.extend_from_slice(first.to_string().as_bytes());
                            t.extend_from_slice(b"): the game ignores the rest of the file from the second.");
                            finding(&mut findings, "fdf_duplicate_mainframe", "warning", line, t);
                        } else {
                            mains.insert(k, line);
                        }
                    }
                }
                if key == b"frame" || key == b"string" || key == b"texture" {
                    for (i, a) in args.iter().enumerate() {
                        if a.kind == K_WORD {
                            if !a.val.is_ascii() {
                                return Err(());
                            }
                            if a.val.eq_ignore_ascii_case(b"INHERITS") {
                                if let Some(rest) = args[i + 1..].iter().find(|x| x.kind == K_STR) {
                                    inherits_raw.push((line, unq(rest.val).to_vec()));
                                }
                            }
                        }
                    }
                }
                stack.push((key, ftype));
            }
        }
        Ok(())
    })?;

    if !stack.is_empty() {
        let mut t = stack.len().to_string().into_bytes();
        t.extend_from_slice(b" block(s) opened with `{` are never closed.");
        finding(&mut findings, "fdf_braces", "warning", 0, t);
    }
    let mut inherits: Vec<(u32, Vec<u8>, bool)> = Vec::with_capacity(inherits_raw.len());
    for (line, parent) in inherits_raw {
        let low = ascii_lower(&parent)?;
        let in_mains = mains.contains_key(&low);
        inherits.push((line, parent, in_mains));
    }
    Ok(LintOut { findings, includes, inherits })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn definitions_and_lint() {
        let defs = definitions(br#"Frame "SPRITE" "BsBa_Bar" { } Frame "Text" "T" { }"#).unwrap();
        assert_eq!(defs, vec![b"bsba_bar".to_vec(), b"t".to_vec()]);
        let defs1 = definitions(br#"Frame "a" { } Frame "B" "c" { Frame "d" { } }"#).unwrap();
        assert_eq!(defs1, vec![b"a".to_vec(), b"c".to_vec()]);
        let r = lint_text(br#"Frame "frame" "A" { Width 1 }"#).unwrap();
        let codes: Vec<&str> = r.findings.iter().map(|f| f.code).collect();
        assert_eq!(codes, vec!["fdf_frame_type"]);
    }

    #[test]
    fn duplicate_include_inherits() {
        let t = br#"IncludeFile "a.fdf", Frame "SIMPLEFRAME" "X" INHERITS "Y" { } Frame "SIMPLEFRAME" "X" { }"#;
        let r = lint_text(t).unwrap();
        assert_eq!(r.includes, vec![(1, b"a.fdf".to_vec())]);
        assert_eq!(r.inherits, vec![(1, b"Y".to_vec(), false)]);
        assert!(r.findings.iter().any(|f| f.code == "fdf_duplicate_mainframe"));
        assert_eq!(definitions(t).unwrap(), vec![b"x".to_vec()]);
    }

    #[test]
    fn missing_comma_font_and_braces() {
        let t = b"Frame \"TEXT\" \"A\" { Font \"x\"\n Height 1, }\n}";
        let r = lint_text(t).unwrap();
        let codes: Vec<&str> = r.findings.iter().map(|f| f.code).collect();
        assert!(codes.contains(&"fdf_missing_comma"));
        assert!(codes.contains(&"fdf_text_font"));
        assert!(codes.contains(&"fdf_braces"));
    }
}
