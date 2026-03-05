#include <iostream>
#include <fstream>
#include <sstream>
#include <vector>
#include <string>
#include <algorithm>
#include <cctype>
#include <iomanip>
#include <sys/stat.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#endif

struct FileInfo {
    std::string path;
    int lines;
    bool has_tests;
    bool is_config;
};

bool str_ends_with(const std::string& str, const std::string& suffix) {
    if (suffix.size() > str.size()) return false;
    return std::equal(suffix.rbegin(), suffix.rend(), str.rbegin());
}

bool str_starts_with(const std::string& str, const std::string& prefix) {
    if (prefix.size() > str.size()) return false;
    return std::equal(prefix.begin(), prefix.end(), str.begin());
}

bool is_config_file(const std::string& filename) {
    std::vector<std::string> config_exts = {".json", ".yaml", ".yml", ".toml", ".ini", ".env", ".cfg", ".conf"};
    std::string lower = filename;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);
    
    for (const auto& ext : config_exts) {
        if (str_ends_with(lower, ext)) {
            return true;
        }
    }
    return false;
}

bool has_test_in_name(const std::string& filename) {
    std::string lower = filename;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);
    return lower.find("test") != std::string::npos || lower.find("spec") != std::string::npos;
}

bool is_binary_file(const std::string& filepath) {
    std::ifstream file(filepath, std::ios::binary);
    if (!file) return true;
    
    char buffer[1024];
    file.read(buffer, sizeof(buffer));
    std::streamsize bytes_read = file.gcount();
    
    int non_printable = 0;
    for (std::streamsize i = 0; i < bytes_read; ++i) {
        unsigned char c = static_cast<unsigned char>(buffer[i]);
        if (c == '\0') return true;
        if (c < 32 && c != '\t' && c != '\n' && c != '\r') {
            non_printable++;
        }
    }
    
    if (bytes_read > 0 && static_cast<double>(non_printable) / bytes_read > 0.3) {
        return true;
    }
    return false;
}

bool should_skip_dir(const std::string& dirname) {
    static const std::vector<std::string> skip_dirs = {
        ".git", "node_modules", "__pycache__", ".venv", "venv", 
        ".env", "env", "target", "build", "dist", ".idea", 
        ".vscode", ".github", ".gitlab", "__MACOSX"
    };
    
    for (const auto& skip : skip_dirs) {
        if (dirname == skip || str_starts_with(dirname, ".")) {
            return true;
        }
    }
    return false;
}

bool should_skip_extension(const std::string& ext) {
    static const std::vector<std::string> skip_exts = {
        ".pyc", ".pyo", ".class", ".o", ".obj", ".exe", ".dll", 
        ".so", ".dylib", ".a", ".lib", ".zip", ".tar", ".gz", 
        ".bz2", ".7z", ".rar", ".jar", ".war", ".ear", ".whl", 
        ".egg", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", 
        ".svg", ".mp3", ".mp4", ".avi", ".mov", ".woff", ".woff2", 
        ".ttf", ".otf", ".eot", ".pdf", ".doc", ".docx", ".xls", 
        ".xlsx", ".db", ".sqlite", ".sqlite3"
    };
    
    std::string lower = ext;
    std::transform(lower.begin(), lower.end(), lower.begin(), ::tolower);
    
    for (const auto& skip : skip_exts) {
        if (lower == skip) {
            return true;
        }
    }
    return false;
}

int count_lines(const std::string& filepath) {
    std::ifstream file(filepath);
    if (!file) return 0;
    
    int count = 0;
    std::string line;
    while (std::getline(file, line)) {
        count++;
    }
    return count;
}

std::string escape_json_string(const std::string& str) {
    std::ostringstream oss;
    for (char c : str) {
        switch (c) {
            case '"': oss << "\\\""; break;
            case '\\': oss << "\\\\"; break;
            case '\b': oss << "\\b"; break;
            case '\f': oss << "\\f"; break;
            case '\n': oss << "\\n"; break;
            case '\r': oss << "\\r"; break;
            case '\t': oss << "\\t"; break;
            default:
                if (static_cast<unsigned char>(c) < 0x20) {
                    oss << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c);
                } else {
                    oss << c;
                }
        }
    }
    return oss.str();
}

std::string join_path(const std::string& a, const std::string& b) {
    if (a.empty()) return b;
    if (a.back() == '/' || a.back() == '\\') {
        return a + b;
    }
    return a + "/" + b;
}

std::string get_relative_path(const std::string& base, const std::string& full) {
    if (str_starts_with(full, base)) {
        std::string rel = full.substr(base.length());
        // Remove leading slash
        while (!rel.empty() && (rel[0] == '/' || rel[0] == '\\')) {
            rel = rel.substr(1);
        }
        return rel;
    }
    return full;
}

#ifdef _WIN32
void scan_directory_win(const std::string& repo_path, const std::string& current_path, std::vector<FileInfo>& results) {
    std::string search_path = current_path + "\\*";
    WIN32_FIND_DATAA find_data;
    HANDLE hFind = FindFirstFileA(search_path.c_str(), &find_data);
    
    if (hFind == INVALID_HANDLE_VALUE) {
        return;
    }
    
    do {
        std::string name = find_data.cFileName;
        
        if (name == "." || name == "..") continue;
        
        std::string full_path = join_path(current_path, name);
        
        if (find_data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
            if (!should_skip_dir(name)) {
                scan_directory_win(repo_path, full_path, results);
            }
        } else {
            std::string ext = "";
            size_t dot_pos = name.rfind('.');
            if (dot_pos != std::string::npos) {
                ext = name.substr(dot_pos);
            }
            
            // Skip hidden files
            if (str_starts_with(name, ".")) continue;
            
            // Skip binary extensions
            if (should_skip_extension(ext)) continue;
            
            // Skip binary files
            if (is_binary_file(full_path)) continue;
            
            FileInfo info;
            info.path = get_relative_path(repo_path, full_path);
            info.lines = count_lines(full_path);
            info.has_tests = has_test_in_name(name);
            info.is_config = is_config_file(name);
            
            results.push_back(info);
        }
    } while (FindNextFileA(hFind, &find_data));
    
    FindClose(hFind);
}
#else
void scan_directory_posix(const std::string& repo_path, const std::string& current_path, std::vector<FileInfo>& results) {
    DIR* dir = opendir(current_path.c_str());
    if (!dir) return;
    
    struct dirent* entry;
    while ((entry = readdir(dir)) != nullptr) {
        std::string name = entry->d_name;
        
        if (name == "." || name == "..") continue;
        
        std::string full_path = join_path(current_path, name);
        
        struct stat statbuf;
        if (stat(full_path.c_str(), &statbuf) != 0) continue;
        
        if (S_ISDIR(statbuf.st_mode)) {
            if (!should_skip_dir(name)) {
                scan_directory_posix(repo_path, full_path, results);
            }
        } else if (S_ISREG(statbuf.st_mode)) {
            std::string ext = "";
            size_t dot_pos = name.rfind('.');
            if (dot_pos != std::string::npos) {
                ext = name.substr(dot_pos);
            }
            
            // Skip hidden files
            if (str_starts_with(name, ".")) continue;
            
            // Skip binary extensions
            if (should_skip_extension(ext)) continue;
            
            // Skip binary files
            if (is_binary_file(full_path)) continue;
            
            FileInfo info;
            info.path = get_relative_path(repo_path, full_path);
            info.lines = count_lines(full_path);
            info.has_tests = has_test_in_name(name);
            info.is_config = is_config_file(name);
            
            results.push_back(info);
        }
    }
    
    closedir(dir);
}
#endif

bool dir_exists(const std::string& path) {
#ifdef _WIN32
    DWORD attr = GetFileAttributesA(path.c_str());
    return attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY);
#else
    struct stat statbuf;
    return stat(path.c_str(), &statbuf) == 0 && S_ISDIR(statbuf.st_mode);
#endif
}

int main(int argc, char* argv[]) {
    if (argc < 2) {
        std::cerr << "Usage: scanner <repo_path>" << std::endl;
        return 1;
    }
    
    std::string repo_path = argv[1];
    
    // Normalize path separators
    std::replace(repo_path.begin(), repo_path.end(), '\\', '/');
    // Remove trailing slash
    while (!repo_path.empty() && (repo_path.back() == '/' || repo_path.back() == '\\')) {
        repo_path.pop_back();
    }
    
    if (!dir_exists(repo_path)) {
        std::cerr << "Error: Path does not exist or is not a directory: " << repo_path << std::endl;
        return 1;
    }
    
    std::vector<FileInfo> results;
    
#ifdef _WIN32
    scan_directory_win(repo_path, repo_path, results);
#else
    scan_directory_posix(repo_path, repo_path, results);
#endif
    
    // Output JSON
    std::cout << "[" << std::endl;
    for (size_t i = 0; i < results.size(); ++i) {
        const auto& info = results[i];
        std::cout << "  {"
                  << "\"path\":\"" << escape_json_string(info.path) << "\","
                  << "\"lines\":" << info.lines << ","
                  << "\"has_tests\":" << (info.has_tests ? "true" : "false") << ","
                  << "\"is_config\":" << (info.is_config ? "true" : "false")
                  << "}";
        if (i < results.size() - 1) {
            std::cout << ",";
        }
        std::cout << std::endl;
    }
    std::cout << "]" << std::endl;
    
    return 0;
}
