use std::borrow::Cow;

use pyo3::prelude::*;

#[pyclass(module = "pyro_postgres", frozen, eq, hash)]
#[derive(Debug, PartialEq, Eq, Hash)]
pub struct BitString {
    bytes: Vec<u8>,
    bit_length: u32,
}

impl From<(Vec<u8>, u32)> for BitString {
    fn from((bytes, bit_length): (Vec<u8>, u32)) -> Self {
        Self { bytes, bit_length }
    }
}

#[pymethods]
impl BitString {
    fn get(&self, bit_index: usize) -> Option<bool> {
        if bit_index >= self.__len__() {
            return None;
        }
        let byte = self.bytes.get(bit_index / 8)?;
        Some(byte & (0x80 >> (bit_index % 8)) != 0)
    }

    fn __len__(&self) -> usize {
        self.bit_length as usize
    }

    fn __bytes__(&self) -> Cow<'_, [u8]> {
        Cow::Borrowed(&self.bytes)
    }

    fn __str__(&self) -> String {
        self.bytes
            .iter()
            .flat_map(|byte| {
                (0..8).map(move |position| {
                    if byte & (0x80 >> position) == 0 {
                        '0'
                    } else {
                        '1'
                    }
                })
            })
            .take(self.__len__())
            .collect()
    }

    fn __repr__(&self) -> String {
        format!("BitString('{}')", self.__str__())
    }
}
