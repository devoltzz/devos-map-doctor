// The protocol-4 pickle writer for the CASC file dict in Rust, the same dict as the Python.
use crate::tvfs::Span;

pub struct Pickle {
    pub out: Vec<u8>,
}

impl Pickle {
    pub fn dicionario() -> Pickle {
        Pickle { out: vec![0x80, 0x04, 0x7d] }
    }

    #[inline]
    fn u32_le(out: &mut Vec<u8>, v: u32) {
        out.extend_from_slice(&v.to_le_bytes());
    }

    pub fn texto(&mut self, b: &[u8]) {
        if b.len() < 256 {
            self.out.push(0x8c);
            self.out.push(b.len() as u8);
        } else {
            self.out.push(0x58);
            Self::u32_le(&mut self.out, b.len() as u32);
        }
        self.out.extend_from_slice(b);
    }

    pub fn bytes(&mut self, b: &[u8]) {
        if b.len() < 256 {
            self.out.push(0x43);
            self.out.push(b.len() as u8);
        } else {
            self.out.push(0x42);
            Self::u32_le(&mut self.out, b.len() as u32);
        }
        self.out.extend_from_slice(b);
    }

    pub fn inteiro(&mut self, v: u32) {
        if v <= 0xFF {
            self.out.push(0x4b);
            self.out.push(v as u8);
        } else if v <= 0xFFFF {
            self.out.push(0x4d);
            self.out.extend_from_slice(&(v as u16).to_le_bytes());
        } else if v <= 0x7FFF_FFFF {
            self.out.push(0x4a);
            self.out.extend_from_slice(&(v as i32).to_le_bytes());
        } else {
            self.out.push(0x8a);
            self.out.push(5);
            self.out.extend_from_slice(&v.to_le_bytes());
            self.out.push(0);
        }
    }

    fn span(&mut self, s: &Span<'_>) {
        self.inteiro(s.off);
        self.inteiro(s.tam);
        self.bytes(s.ekey);
        self.out.push(0x87);
    }

    pub fn entrada(&mut self, chave: &[u8], original: &[u8], spans: &[Span<'_>]) {
        self.texto(chave);
        self.texto(original);
        self.out.push(0x5d);
        if !spans.is_empty() {
            self.out.push(0x28);
            for s in spans {
                self.span(s);
            }
            self.out.push(0x65);
        }
        self.out.push(0x86);
        self.out.push(0x73);
    }

    pub fn fim(mut self) -> Vec<u8> {
        self.out.push(0x2e);
        self.out
    }
}
