// The reference table scanner of reforged_check.reference() in Rust, the same tables as the Python.
const KEYWORDS: &[&[u8]] = &[
    b"globals", b"endglobals", b"native", b"constant", b"type", b"extends", b"function", b"endfunction",
    b"takes", b"returns", b"nothing", b"local", b"array", b"set", b"call", b"if", b"then", b"elseif", b"else",
    b"endif", b"loop", b"endloop", b"exitwhen", b"return", b"debug", b"and", b"or", b"not", b"true", b"false",
    b"null",
];

pub struct Tables {
    pub natives: Vec<(Vec<u8>, u32)>,
    pub natives_globals: Vec<Vec<u8>>,
    pub ai_natives: Vec<(Vec<u8>, u32)>,
    pub functions: Vec<(Vec<u8>, u32)>,
    pub functions_globals: Vec<Vec<u8>>,
}

#[derive(Clone, Copy)]
enum Tok<'a> {
    Word(&'a [u8]),
    Punct(u8),
    Nl,
    Other,
    Eof,
}

fn next_tok<'a>(s: &'a [u8], pos: &mut usize) -> Tok<'a> {
    let n = s.len();
    loop {
        if *pos >= n {
            return Tok::Eof;
        }
        let c = s[*pos];
        if c == b' ' || c == b'\t' || c == 0x0b || c == 0x0c {
            *pos += 1;
            continue;
        }
        if c == 0xef && *pos + 2 < n && s[*pos + 1] == 0xbb && s[*pos + 2] == 0xbf {
            *pos += 3;
            continue;
        }
        break;
    }
    let c = s[*pos];
    if c == b'\n' {
        *pos += 1;
        return Tok::Nl;
    }
    if c == b'\r' {
        if *pos + 1 < n && s[*pos + 1] == b'\n' {
            *pos += 2;
        } else {
            *pos += 1;
        }
        return Tok::Nl;
    }
    if c == b'/' && *pos + 1 < n && s[*pos + 1] == b'/' {
        *pos += 2;
        while *pos < n {
            let d = s[*pos];
            if d == b'\n' {
                break;
            }
            if d == b'\r' && *pos + 1 < n && s[*pos + 1] == b'\n' {
                break;
            }
            *pos += 1;
        }
        if *pos < n && s[*pos] == b'\r' && *pos + 1 < n && s[*pos + 1] == b'\n' {
            *pos += 2;
            return Tok::Nl;
        }
        if *pos < n && s[*pos] == b'\n' {
            *pos += 1;
        }
        return Tok::Nl;
    }
    if c == b'"' {
        *pos += 1;
        while *pos < n {
            let d = s[*pos];
            if d == b'\\' && *pos + 1 < n {
                *pos += 2;
                continue;
            }
            *pos += 1;
            if d == b'"' {
                break;
            }
        }
        return Tok::Other;
    }
    if c == b'\'' {
        *pos += 1;
        while *pos < n {
            let d = s[*pos];
            if d == b'\\' && *pos + 1 < n {
                *pos += 2;
                continue;
            }
            *pos += 1;
            if d == b'\'' {
                break;
            }
        }
        return Tok::Other;
    }
    if c.is_ascii_alphabetic() || c == b'_' {
        let a = *pos;
        *pos += 1;
        while *pos < n && (s[*pos].is_ascii_alphanumeric() || s[*pos] == b'_') {
            *pos += 1;
        }
        return Tok::Word(&s[a..*pos]);
    }
    if c == b',' || c == b'(' || c == b')' || c == b'=' {
        *pos += 1;
        return Tok::Punct(c);
    }
    *pos += 1;
    Tok::Other
}

struct P<'a> {
    s: &'a [u8],
    pos: usize,
    tok: Tok<'a>,
}

impl<'a> P<'a> {
    fn new(s: &'a [u8]) -> P<'a> {
        let mut pos = 0;
        let tok = next_tok(s, &mut pos);
        P { s, pos, tok }
    }
    fn adv(&mut self) {
        self.tok = next_tok(self.s, &mut self.pos);
    }
    fn is_word(&self, w: &[u8]) -> bool {
        matches!(self.tok, Tok::Word(x) if x == w)
    }
    fn expect_word(&mut self, w: &[u8]) -> Result<(), ()> {
        if self.is_word(w) {
            self.adv();
            Ok(())
        } else {
            Err(())
        }
    }
    fn ident(&mut self) -> Result<&'a [u8], ()> {
        match self.tok {
            Tok::Word(w) if !KEYWORDS.contains(&w) => {
                self.adv();
                Ok(w)
            }
            _ => Err(()),
        }
    }
    fn end_line(&mut self) -> Result<(), ()> {
        match self.tok {
            Tok::Nl => {
                self.adv();
                Ok(())
            }
            Tok::Eof => Ok(()),
            _ => Err(()),
        }
    }
    fn skip_nl(&mut self) {
        while matches!(self.tok, Tok::Nl) {
            self.adv();
        }
    }
    fn signature(&mut self) -> Result<(Vec<u8>, u32), ()> {
        let name = self.ident()?.to_vec();
        self.expect_word(b"takes")?;
        let mut nparams: u32 = 0;
        if self.is_word(b"nothing") {
            self.adv();
        } else {
            loop {
                self.ident()?;
                self.ident()?;
                nparams += 1;
                if matches!(self.tok, Tok::Punct(b',')) {
                    self.adv();
                } else {
                    break;
                }
            }
        }
        self.expect_word(b"returns")?;
        if self.is_word(b"nothing") {
            self.adv();
        } else {
            self.ident()?;
        }
        self.end_line()?;
        Ok((name, nparams))
    }
}

fn parse_one(text: &[u8], natives: bool, functions: bool, globals: bool) -> Result<(Vec<(Vec<u8>, u32)>, Vec<Vec<u8>>), ()> {
    let mut p = P::new(text);
    let mut decls = Vec::new();
    let mut globs = Vec::new();
    loop {
        p.skip_nl();
        if matches!(p.tok, Tok::Eof) {
            break;
        }
        let mut is_constant = false;
        if p.is_word(b"constant") {
            is_constant = true;
            p.adv();
        }
        if p.is_word(b"function") {
            p.adv();
            let sig = p.signature()?;
            if functions {
                decls.push(sig);
            }
            loop {
                match p.tok {
                    Tok::Eof => return Err(()),
                    Tok::Word(w) if w == b"endfunction" => {
                        p.adv();
                        break;
                    }
                    _ => p.adv(),
                }
            }
            p.end_line()?;
        } else if p.is_word(b"native") {
            p.adv();
            let sig = p.signature()?;
            if natives {
                decls.push(sig);
            }
        } else if !is_constant && p.is_word(b"globals") {
            p.adv();
            p.end_line()?;
            loop {
                p.skip_nl();
                if matches!(p.tok, Tok::Eof) {
                    return Err(());
                }
                if p.is_word(b"endglobals") {
                    p.adv();
                    p.end_line()?;
                    break;
                }
                if p.is_word(b"constant") {
                    p.adv();
                }
                p.ident()?;
                if p.is_word(b"array") {
                    p.adv();
                }
                if globals {
                    globs.push(p.ident()?.to_vec());
                } else {
                    p.ident()?;
                }
                if matches!(p.tok, Tok::Punct(b'=')) {
                    p.adv();
                    while !matches!(p.tok, Tok::Nl | Tok::Eof) {
                        p.adv();
                    }
                }
                p.end_line()?;
            }
        } else if !is_constant && p.is_word(b"type") {
            p.adv();
            p.ident()?;
            p.expect_word(b"extends")?;
            p.ident()?;
            p.end_line()?;
        } else {
            return Err(());
        }
    }
    Ok((decls, globs))
}

pub fn reference(common: &[u8], blizzard: &[u8], ai: &[u8]) -> Result<Tables, ()> {
    let (natives, common_globals) = parse_one(common, true, false, true)?;
    let (functions, blizzard_globals) = parse_one(blizzard, false, true, true)?;
    let (ai_natives, _) = parse_one(ai, true, false, false)?;
    Ok(Tables {
        natives,
        natives_globals: common_globals,
        ai_natives,
        functions,
        functions_globals: blizzard_globals,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reference_tables() {
        let common = b"// comment\r\nconstant native GetThing takes nothing returns integer\r\n\
                       native Two takes integer a, real b returns nothing\n\
                       type agent extends handle\nglobals\n    constant integer G = 1 + 2\n    unit U\nendglobals\n";
        let blizzard = b"function Foo takes integer a, integer b returns nothing\n    local integer x\n    set x = 1 // endfunction\n    if x == 1 then\n        set x = 2\n    endif\nendfunction\n\
                         globals\n    boolean BJ = false\nendglobals\n";
        let ai = b"native AIThing takes nothing returns nothing\n";
        let t = reference(common, blizzard, ai).unwrap();
        assert_eq!(t.natives, vec![(b"GetThing".to_vec(), 0), (b"Two".to_vec(), 2)]);
        assert_eq!(t.ai_natives, vec![(b"AIThing".to_vec(), 0)]);
        assert_eq!(t.functions, vec![(b"Foo".to_vec(), 2)]);
        assert_eq!(t.natives_globals, vec![b"G".to_vec(), b"U".to_vec()]);
        assert_eq!(t.functions_globals, vec![b"BJ".to_vec()]);
    }

    #[test]
    fn reference_refuses_bad_text() {
        assert!(reference(b"not a script\n", b"", b"").is_err());
        assert!(reference(b"", b"function F takes nothing returns nothing\n", b"").is_err());
    }
}
