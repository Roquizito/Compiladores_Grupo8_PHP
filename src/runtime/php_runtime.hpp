// ============================================================================
// Biblioteca de Runtime Header-Only C++20 — Transpilador PHP 8.2+ -> C++20
// Compiladores e Paradigmas de Programação (UERN 2026.2) — Grupo 8
// ============================================================================
#ifndef PHP_RUNTIME_HPP
#define PHP_RUNTIME_HPP

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <coroutine>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <functional>
#include <iomanip>
#include <iostream>
#include <memory>
#include <optional>
#include <regex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <variant>
#include <vector>

namespace php_rt {

// ----------------------------------------------------------------------------
// Formatação de valores compatível com PHP (precision = 14)
// ----------------------------------------------------------------------------
inline std::string to_string(const std::string& v) { return v; }
inline std::string to_string(const char* v) { return std::string(v ? v : ""); }
inline std::string to_string(int v) { return std::to_string(v); }
inline std::string to_string(long long v) { return std::to_string(v); }
inline std::string to_string(std::size_t v) { return std::to_string(v); }
inline std::string to_string(bool v) { return v ? "1" : ""; }
inline std::string to_string(double v) {
    std::ostringstream oss;
    oss << std::setprecision(14) << v;
    return oss.str();
}

// ----------------------------------------------------------------------------
// Tipo Dinâmico PhpVar (std::variant) para variáveis retipadas em runtime
// ----------------------------------------------------------------------------
class PhpVar {
public:
    using Storage = std::variant<std::monostate, bool, int, double, std::string>;

    PhpVar() : data_(std::monostate{}) {}
    PhpVar(std::nullptr_t) : data_(std::monostate{}) {}
    PhpVar(bool v) : data_(v) {}
    PhpVar(int v) : data_(v) {}
    PhpVar(double v) : data_(v) {}
    PhpVar(const char* v) : data_(std::string(v ? v : "")) {}
    PhpVar(std::string v) : data_(std::move(v)) {}

    PhpVar& operator=(std::nullptr_t) { data_ = std::monostate{}; return *this; }
    PhpVar& operator=(bool v) { data_ = v; return *this; }
    PhpVar& operator=(int v) { data_ = v; return *this; }
    PhpVar& operator=(double v) { data_ = v; return *this; }
    PhpVar& operator=(const char* v) { data_ = std::string(v ? v : ""); return *this; }
    PhpVar& operator=(std::string v) { data_ = std::move(v); return *this; }

    std::string type_name() const {
        return std::visit([](const auto& val) -> std::string {
            using T = std::decay_t<decltype(val)>;
            if constexpr (std::is_same_v<T, std::monostate>) return "NULL";
            else if constexpr (std::is_same_v<T, bool>) return "boolean";
            else if constexpr (std::is_same_v<T, int>) return "integer";
            else if constexpr (std::is_same_v<T, double>) return "double";
            else return "string";
        }, data_);
    }

    double as_double() const {
        return std::visit([](const auto& val) -> double {
            using T = std::decay_t<decltype(val)>;
            if constexpr (std::is_same_v<T, std::monostate>) return 0.0;
            else if constexpr (std::is_same_v<T, bool>) return val ? 1.0 : 0.0;
            else if constexpr (std::is_same_v<T, int>) return static_cast<double>(val);
            else if constexpr (std::is_same_v<T, double>) return val;
            else {
                try { return std::stod(val); } catch (...) { return 0.0; }
            }
        }, data_);
    }

    int as_int() const {
        return static_cast<int>(as_double());
    }

    bool as_bool() const {
        return std::visit([](const auto& val) -> bool {
            using T = std::decay_t<decltype(val)>;
            if constexpr (std::is_same_v<T, std::monostate>) return false;
            else if constexpr (std::is_same_v<T, bool>) return val;
            else if constexpr (std::is_same_v<T, int>) return val != 0;
            else if constexpr (std::is_same_v<T, double>) return val != 0.0;
            else return !val.empty() && val != "0";
        }, data_);
    }

    std::string as_string() const {
        return std::visit([](const auto& val) -> std::string {
            using T = std::decay_t<decltype(val)>;
            if constexpr (std::is_same_v<T, std::monostate>) return "";
            else return php_rt::to_string(val);
        }, data_);
    }

    operator double() const { return as_double(); }
    operator int() const { return as_int(); }
    operator bool() const { return as_bool(); }
    operator std::string() const { return as_string(); }

    const Storage& raw() const { return data_; }

    friend std::ostream& operator<<(std::ostream& os, const PhpVar& v) {
        return os << v.as_string();
    }

private:
    Storage data_;
};

inline std::string to_string(const PhpVar& v) { return v.as_string(); }

// Operadores aritméticos e relacionais auxiliares para PhpVar
inline double operator+(const PhpVar& a, const PhpVar& b) { return a.as_double() + b.as_double(); }
inline double operator-(const PhpVar& a, const PhpVar& b) { return a.as_double() - b.as_double(); }
inline double operator*(const PhpVar& a, const PhpVar& b) { return a.as_double() * b.as_double(); }
inline double operator/(const PhpVar& a, const PhpVar& b) { return a.as_double() / b.as_double(); }
inline int operator%(const PhpVar& a, const PhpVar& b) { return a.as_int() % b.as_int(); }
inline bool operator==(const PhpVar& a, const PhpVar& b) { return a.as_string() == b.as_string(); }
inline bool operator!=(const PhpVar& a, const PhpVar& b) { return !(a == b); }
inline bool operator<(const PhpVar& a, const PhpVar& b) { return a.as_double() < b.as_double(); }
inline bool operator<=(const PhpVar& a, const PhpVar& b) { return a.as_double() <= b.as_double(); }
inline bool operator>(const PhpVar& a, const PhpVar& b) { return a.as_double() > b.as_double(); }
inline bool operator>=(const PhpVar& a, const PhpVar& b) { return a.as_double() >= b.as_double(); }

// Sobrecargas mistas sem ambiguidade entre PhpVar e escalares aritméticos / strings
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator+(const PhpVar& a, T b) { return a.as_double() + static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator+(T a, const PhpVar& b) { return static_cast<double>(a) + b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator-(const PhpVar& a, T b) { return a.as_double() - static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator-(T a, const PhpVar& b) { return static_cast<double>(a) - b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator*(const PhpVar& a, T b) { return a.as_double() * static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator*(T a, const PhpVar& b) { return static_cast<double>(a) * b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator/(const PhpVar& a, T b) { return a.as_double() / static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline double operator/(T a, const PhpVar& b) { return static_cast<double>(a) / b.as_double(); }
template <typename T>
    requires (std::is_integral_v<T> && !std::is_same_v<T, bool>)
inline int operator%(const PhpVar& a, T b) { return a.as_int() % static_cast<int>(b); }
template <typename T>
    requires (std::is_integral_v<T> && !std::is_same_v<T, bool>)
inline int operator%(T a, const PhpVar& b) { return static_cast<int>(a) % b.as_int(); }

template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator==(const PhpVar& a, T b) { return a.as_double() == static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator==(T a, const PhpVar& b) { return static_cast<double>(a) == b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator!=(const PhpVar& a, T b) { return !(a == b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator!=(T a, const PhpVar& b) { return !(a == b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator<(const PhpVar& a, T b) { return a.as_double() < static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator<(T a, const PhpVar& b) { return static_cast<double>(a) < b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator<=(const PhpVar& a, T b) { return a.as_double() <= static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator<=(T a, const PhpVar& b) { return static_cast<double>(a) <= b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator>(const PhpVar& a, T b) { return a.as_double() > static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator>(T a, const PhpVar& b) { return static_cast<double>(a) > b.as_double(); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator>=(const PhpVar& a, T b) { return a.as_double() >= static_cast<double>(b); }
template <typename T>
    requires (std::is_arithmetic_v<T> && !std::is_same_v<T, bool>)
inline bool operator>=(T a, const PhpVar& b) { return static_cast<double>(a) >= b.as_double(); }

inline bool operator==(const PhpVar& a, const std::string& b) { return a.as_string() == b; }
inline bool operator==(const std::string& a, const PhpVar& b) { return a == b.as_string(); }
inline bool operator!=(const PhpVar& a, const std::string& b) { return a.as_string() != b; }
inline bool operator!=(const std::string& a, const PhpVar& b) { return a != b.as_string(); }
inline bool operator==(const PhpVar& a, const char* b) { return a.as_string() == (b ? b : ""); }
inline bool operator==(const char* a, const PhpVar& b) { return std::string(a ? a : "") == b.as_string(); }
inline bool operator!=(const PhpVar& a, const char* b) { return !(a == b); }
inline bool operator!=(const char* a, const PhpVar& b) { return !(a == b); }

// Divisão PHP (sempre em ponto flutuante: 5 / 2 == 2.5)
template <typename A, typename B>
inline double div(const A& a, const B& b) {
    return static_cast<double>(a) / static_cast<double>(b);
}

// Concatenação de strings PHP (operador '.')
template <typename A, typename B>
inline std::string concat(const A& a, const B& b) {
    return to_string(a) + to_string(b);
}

// ----------------------------------------------------------------------------
// Array Associativo Ordenado (preserva ordem de inserção como arrays PHP)
// ----------------------------------------------------------------------------
template <typename K, typename V>
class AssocArray {
public:
    using Entry = std::pair<K, V>;

    AssocArray() = default;
    AssocArray(std::initializer_list<Entry> init) {
        for (const auto& kv : init) {
            (*this)[kv.first] = kv.second;
        }
    }

    V& operator[](const K& key) {
        for (auto& kv : entries_) {
            if (kv.first == key) return kv.second;
        }
        entries_.emplace_back(key, V{});
        return entries_.back().second;
    }

    const V& operator[](const K& key) const {
        for (const auto& kv : entries_) {
            if (kv.first == key) return kv.second;
        }
        static const V empty{};
        return empty;
    }

    std::size_t size() const { return entries_.size(); }
    bool empty() const { return entries_.empty(); }
    auto begin() { return entries_.begin(); }
    auto end() { return entries_.end(); }
    auto begin() const { return entries_.begin(); }
    auto end() const { return entries_.end(); }

private:
    std::vector<Entry> entries_;
};

// ----------------------------------------------------------------------------
// Corrotina / Generator<K, V> usando C++20 <coroutine> (co_yield)
// ----------------------------------------------------------------------------
template <typename K, typename V>
class Generator {
public:
    struct promise_type {
        std::optional<std::pair<K, V>> current_value;
        std::exception_ptr exception;

        Generator get_return_object() {
            return Generator{std::coroutine_handle<promise_type>::from_promise(*this)};
        }
        std::suspend_always initial_suspend() noexcept { return {}; }
        std::suspend_always final_suspend() noexcept { return {}; }
        std::suspend_always yield_value(std::pair<K, V> val) noexcept {
            current_value = std::move(val);
            return {};
        }
        void return_void() noexcept {}
        void unhandled_exception() { exception = std::current_exception(); }
    };

    explicit Generator(std::coroutine_handle<promise_type> h) : handle_(h) {}
    Generator(const Generator&) = delete;
    Generator& operator=(const Generator&) = delete;

    Generator(Generator&& other) noexcept
        : handle_(other.handle_), started_(other.started_) {
        other.handle_ = nullptr;
        other.started_ = false;
    }

    Generator& operator=(Generator&& other) noexcept {
        if (this != &other) {
            if (handle_) handle_.destroy();
            handle_ = other.handle_;
            started_ = other.started_;
            other.handle_ = nullptr;
            other.started_ = false;
        }
        return *this;
    }

    ~Generator() {
        if (handle_) handle_.destroy();
    }

    bool valid() {
        ensure_started();
        return handle_ && !handle_.done() && handle_.promise().current_value.has_value();
    }

    const K& key() {
        ensure_started();
        return handle_.promise().current_value->first;
    }

    const V& current() {
        ensure_started();
        return handle_.promise().current_value->second;
    }

    void next() {
        ensure_started();
        if (handle_ && !handle_.done()) {
            handle_.promise().current_value.reset();
            handle_.resume();
            if (handle_.promise().exception) {
                std::rethrow_exception(handle_.promise().exception);
            }
        }
    }

private:
    void ensure_started() {
        if (!started_ && handle_ && !handle_.done()) {
            started_ = true;
            handle_.resume();
            if (handle_.promise().exception) {
                std::rethrow_exception(handle_.promise().exception);
            }
        }
    }

    std::coroutine_handle<promise_type> handle_{};
    bool started_{false};
};

// ----------------------------------------------------------------------------
// Tratamento de Exceções, Asserções e Guarda RAII para bloco 'finally'
// ----------------------------------------------------------------------------
class Exception : public std::runtime_error {
public:
    explicit Exception(const std::string& message = "") : std::runtime_error(message) {}
    std::string getMessage() const { return what(); }
};

class AssertionError : public Exception {
public:
    explicit AssertionError(const std::string& message = "Assertion failed")
        : Exception(message) {}
};

class Finally {
public:
    explicit Finally(std::function<void()> fn) : fn_(std::move(fn)) {}
    Finally(const Finally&) = delete;
    Finally& operator=(const Finally&) = delete;
    ~Finally() {
        if (fn_) fn_();
    }
private:
    std::function<void()> fn_;
};

// ----------------------------------------------------------------------------
// Biblioteca Padrão PHP (Funções Built-in)
// ----------------------------------------------------------------------------
inline std::string gettype(int) { return "integer"; }
inline std::string gettype(double) { return "double"; }
inline std::string gettype(bool) { return "boolean"; }
inline std::string gettype(const std::string&) { return "string"; }
inline std::string gettype(const char*) { return "string"; }
inline std::string gettype(std::nullptr_t) { return "NULL"; }
inline std::string gettype(const PhpVar& v) { return v.type_name(); }
template <typename T>
inline std::string gettype(const std::vector<T>&) { return "array"; }
template <typename K, typename V>
inline std::string gettype(const AssocArray<K, V>&) { return "array"; }

inline double microtime(bool /*as_float*/ = true) {
    using namespace std::chrono;
    auto now = system_clock::now().time_since_epoch();
    return duration<double>(now).count();
}

inline bool is_numeric(const std::string& s) {
    static const std::regex num_re(R"(^\s*[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?\s*$)");
    return std::regex_match(s, num_re);
}

inline bool is_numeric(int) { return true; }
inline bool is_numeric(double) { return true; }
inline bool is_numeric(const PhpVar& v) {
    auto tn = v.type_name();
    if (tn == "integer" || tn == "double") return true;
    if (tn == "string") return is_numeric(v.as_string());
    return false;
}

template <typename T>
inline bool in_array(const T& needle, const std::vector<T>& haystack) {
    return std::find(haystack.begin(), haystack.end(), needle) != haystack.end();
}
template <typename K, typename V>
inline bool in_array(const V& needle, const AssocArray<K, V>& haystack) {
    for (const auto& [k, v] : haystack) {
        (void)k;
        if (v == needle) return true;
    }
    return false;
}

inline int preg_match(const std::string& php_pattern, const std::string& subject) {
    if (php_pattern.size() < 2) return 0;
    char delim = php_pattern.front();
    auto last_pos = php_pattern.rfind(delim);
    if (last_pos == std::string::npos || last_pos == 0) return 0;
    std::string body = php_pattern.substr(1, last_pos - 1);
    std::string flags = php_pattern.substr(last_pos + 1);
    auto opts = std::regex_constants::ECMAScript;
    if (flags.find('i') != std::string::npos) {
        opts |= std::regex_constants::icase;
    }
    std::regex re(body, opts);
    return std::regex_search(subject, re) ? 1 : 0;
}

inline std::string bin2hex(const std::string& input) {
    static constexpr char hex_digits[] = "0123456789abcdef";
    std::string out;
    out.reserve(input.size() * 2);
    for (unsigned char c : input) {
        out.push_back(hex_digits[c >> 4]);
        out.push_back(hex_digits[c & 0x0F]);
    }
    return out;
}

inline std::string base64_encode(const std::string& input) {
    static constexpr char table[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    out.reserve(((input.size() + 2) / 3) * 4);
    int val = 0;
    int valb = -6;
    for (unsigned char c : input) {
        val = (val << 8) + c;
        valb += 8;
        while (valb >= 0) {
            out.push_back(table[(val >> valb) & 0x3F]);
            valb -= 6;
        }
    }
    if (valb > -6) {
        out.push_back(table[((val << 8) >> (valb + 8)) & 0x3F]);
    }
    while (out.size() % 4 != 0) {
        out.push_back('=');
    }
    return out;
}

template <typename Fn, typename T>
inline auto array_map(Fn&& fn, const std::vector<T>& arr) {
    using R = std::decay_t<std::invoke_result_t<Fn, const T&>>;
    std::vector<R> result;
    result.reserve(arr.size());
    for (const auto& item : arr) {
        result.push_back(fn(item));
    }
    return result;
}

template <typename T>
inline std::string implode(const std::string& sep, const std::vector<T>& arr) {
    std::ostringstream oss;
    for (std::size_t i = 0; i < arr.size(); ++i) {
        if (i > 0) oss << sep;
        oss << to_string(arr[i]);
    }
    return oss.str();
}

inline std::string strtoupper(std::string s) {
    for (char& c : s) {
        c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    }
    return s;
}

inline std::string strtolower(std::string s) {
    for (char& c : s) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return s;
}

inline int strlen(const std::string& s) {
    return static_cast<int>(s.size());
}

template <typename T>
inline int count(const std::vector<T>& v) {
    return static_cast<int>(v.size());
}
template <typename K, typename V>
inline int count(const AssocArray<K, V>& m) {
    return static_cast<int>(m.size());
}

inline int abs(int v) { return std::abs(v); }
inline double abs(double v) { return std::fabs(v); }
inline double abs(const PhpVar& v) { return std::fabs(v.as_double()); }

inline void php_assert(bool condition, const std::string& message = "Assertion failed") {
    if (!condition) {
        throw AssertionError(message);
    }
}

inline void var_dump(bool v) {
    std::cout << "bool(" << (v ? "true" : "false") << ")\n";
}
inline void var_dump(int v) {
    std::cout << "int(" << v << ")\n";
}
inline void var_dump(double v) {
    std::cout << "float(" << to_string(v) << ")\n";
}
inline void var_dump(const std::string& v) {
    std::cout << "string(" << v.size() << ") \"" << v << "\"\n";
}
inline void var_dump(const char* v) {
    var_dump(std::string(v ? v : ""));
}
inline void var_dump(std::nullptr_t) {
    std::cout << "NULL\n";
}
inline void var_dump(const PhpVar& v) {
    std::visit([](const auto& val) {
        using T = std::decay_t<decltype(val)>;
        if constexpr (std::is_same_v<T, std::monostate>) var_dump(nullptr);
        else var_dump(val);
    }, v.raw());
}

inline PhpVar readline(const std::string& prompt = "") {
    if (!prompt.empty()) {
        std::cout << prompt;
    }
    std::string line;
    std::getline(std::cin, line);
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }
    return PhpVar(line);
}

} // namespace php_rt

#endif // PHP_RUNTIME_HPP
