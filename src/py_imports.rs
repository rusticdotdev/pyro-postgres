use pyo3::prelude::*;
use pyo3::sync::PyOnceLock;
use pyo3::types::PyType;

static DECIMAL_CLASS: PyOnceLock<Py<PyType>> = PyOnceLock::new();
static IPV4_INTERFACE_CLASS: PyOnceLock<Py<PyType>> = PyOnceLock::new();
static IPV4_NETWORK_CLASS: PyOnceLock<Py<PyType>> = PyOnceLock::new();
static IPV6_INTERFACE_CLASS: PyOnceLock<Py<PyType>> = PyOnceLock::new();
static IPV6_NETWORK_CLASS: PyOnceLock<Py<PyType>> = PyOnceLock::new();
static JSON_MODULE: PyOnceLock<Py<PyModule>> = PyOnceLock::new();

pub fn get_decimal_class(py: Python<'_>) -> PyResult<&Bound<'_, PyType>> {
    DECIMAL_CLASS
        .get_or_try_init(py, || {
            let decimal = py.import("decimal")?;
            let cls = decimal.getattr("Decimal")?.cast_into::<PyType>()?;
            Ok(cls.unbind())
        })
        .map(|cls| cls.bind(py))
}

pub fn get_ipv4_interface_class(py: Python<'_>) -> PyResult<&Bound<'_, PyType>> {
    IPV4_INTERFACE_CLASS.import(py, "ipaddress", "IPv4Interface")
}

pub fn get_ipv4_network_class(py: Python<'_>) -> PyResult<&Bound<'_, PyType>> {
    IPV4_NETWORK_CLASS.import(py, "ipaddress", "IPv4Network")
}

pub fn get_ipv6_interface_class(py: Python<'_>) -> PyResult<&Bound<'_, PyType>> {
    IPV6_INTERFACE_CLASS.import(py, "ipaddress", "IPv6Interface")
}

pub fn get_ipv6_network_class(py: Python<'_>) -> PyResult<&Bound<'_, PyType>> {
    IPV6_NETWORK_CLASS.import(py, "ipaddress", "IPv6Network")
}

pub fn get_json_module(py: Python<'_>) -> PyResult<&Bound<'_, PyModule>> {
    JSON_MODULE
        .get_or_try_init(py, || {
            let json = py.import("json")?;
            Ok(json.unbind())
        })
        .map(|m| m.bind(py))
}
