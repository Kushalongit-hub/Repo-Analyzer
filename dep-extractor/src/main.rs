use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::path::Path;

#[derive(Debug, Serialize, Deserialize)]
struct Dependency {
    name: String,
    version: String,
}

#[derive(Debug, Serialize, Deserialize)]
struct DepEntry {
    language: String,
    package_manager: String,
    dependencies: Vec<Dependency>,
}

#[derive(Debug, Deserialize)]
struct CargoToml {
    dependencies: Option<HashMap<String, toml::Value>>,
}

#[derive(Debug, Deserialize)]
struct PackageJson {
    dependencies: Option<HashMap<String, String>>,
    #[serde(rename = "devDependencies")]
    dev_dependencies: Option<HashMap<String, String>>,
}

fn parse_cargo_toml(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();

    match toml::from_str::<CargoToml>(content) {
        Ok(cargo) => {
            if let Some(dependencies) = cargo.dependencies {
                for (name, value) in dependencies {
                    let version = match value {
                        toml::Value::String(v) => v,
                        toml::Value::Table(t) => t
                            .get("version")
                            .and_then(|v| v.as_str())
                            .map(|s| s.to_string())
                            .unwrap_or_else(|| "*".to_string()),
                        _ => "*".to_string(),
                    };
                    deps.push(Dependency { name, version });
                }
            }
        }
        Err(e) => eprintln!("Warning: Failed to parse Cargo.toml: {}", e),
    }

    deps
}

fn parse_requirements_txt(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();
    let re = regex::Regex::new(r"^([a-zA-Z0-9_-]+)\s*(?:==|>=|<=|~=|!=|>|<)?\s*([0-9a-zA-Z._-]*)")
        .unwrap();

    for line in content.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') || line.starts_with('-') {
            continue;
        }

        if let Some(caps) = re.captures(line) {
            let name = caps
                .get(1)
                .map(|m| m.as_str().to_string())
                .unwrap_or_default();
            let version = caps
                .get(2)
                .map(|m| m.as_str().to_string())
                .unwrap_or_else(|| "*".to_string());
            if !name.is_empty() {
                deps.push(Dependency { name, version });
            }
        }
    }

    deps
}

fn parse_package_json(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();

    match serde_json::from_str::<PackageJson>(content) {
        Ok(package) => {
            if let Some(dependencies) = package.dependencies {
                for (name, version) in dependencies {
                    deps.push(Dependency { name, version });
                }
            }
            if let Some(dev_deps) = package.dev_dependencies {
                for (name, version) in dev_deps {
                    deps.push(Dependency { name, version });
                }
            }
        }
        Err(e) => eprintln!("Warning: Failed to parse package.json: {}", e),
    }

    deps
}

fn parse_cmake_lists(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();
    let re = regex::Regex::new(r"find_package\s*\(\s*([a-zA-Z0-9_-]+)").unwrap();

    for caps in re.captures_iter(content) {
        if let Some(m) = caps.get(1) {
            deps.push(Dependency {
                name: m.as_str().to_string(),
                version: "*".to_string(),
            });
        }
    }

    deps
}

fn parse_go_mod(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();
    let re = regex::Regex::new(r"^\s*([a-zA-Z0-9._/-]+)\s+v([0-9a-zA-Z._-+]+)").unwrap();
    let mut in_require = false;

    for line in content.lines() {
        let trimmed = line.trim();

        if trimmed.starts_with("require (") {
            in_require = true;
            continue;
        }

        if in_require && trimmed == ")" {
            in_require = false;
            continue;
        }

        if in_require || trimmed.starts_with("require ") {
            let line_to_parse = if trimmed.starts_with("require ") {
                &trimmed[8..]
            } else {
                trimmed
            };

            if let Some(caps) = re.captures(line_to_parse) {
                let name = caps
                    .get(1)
                    .map(|m| m.as_str().to_string())
                    .unwrap_or_default();
                let version = caps
                    .get(2)
                    .map(|m| m.as_str().to_string())
                    .unwrap_or_else(|| "*".to_string());
                if !name.is_empty() {
                    deps.push(Dependency { name, version });
                }
            }
        }
    }

    deps
}

fn parse_build_gradle(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();
    let pattern =
        r#"(?:implementation|compile|api|testImplementation)\s+['"]([^:]+):([^:]+):([^'"]+)['"]#"#;
    let re = regex::Regex::new(pattern).unwrap();

    for caps in re.captures_iter(content) {
        let group = caps.get(1).map(|m| m.as_str()).unwrap_or("");
        let name = caps.get(2).map(|m| m.as_str()).unwrap_or("");
        let version = caps.get(3).map(|m| m.as_str()).unwrap_or("*");

        if !name.is_empty() {
            deps.push(Dependency {
                name: format!("{}:{}", group, name),
                version: version.to_string(),
            });
        }
    }

    deps
}

fn parse_pom_xml(content: &str) -> Vec<Dependency> {
    let mut deps = Vec::new();
    let re = regex::Regex::new(r"<dependency>.*?<groupId>([^<]+)</groupId>.*?<artifactId>([^<]+)</artifactId>(?:.*?<version>([^<]+)</version>)?.*?</dependency>")
        .unwrap();

    for caps in re.captures_iter(content) {
        let group = caps.get(1).map(|m| m.as_str()).unwrap_or("");
        let artifact = caps.get(2).map(|m| m.as_str()).unwrap_or("");
        let version = caps.get(3).map(|m| m.as_str()).unwrap_or("*");

        if !artifact.is_empty() {
            deps.push(Dependency {
                name: format!("{}:{}", group, artifact),
                version: version.to_string(),
            });
        }
    }

    deps
}

fn main() {
    let args: Vec<String> = std::env::args().collect();

    if args.len() < 2 {
        eprintln!("Usage: dep-extractor <repo_path>");
        std::process::exit(1);
    }

    let repo_path = Path::new(&args[1]);

    if !repo_path.exists() {
        eprintln!("Error: Path does not exist: {}", repo_path.display());
        std::process::exit(1);
    }

    let mut results: Vec<DepEntry> = Vec::new();

    // Check for Cargo.toml
    let cargo_path = repo_path.join("Cargo.toml");
    if cargo_path.exists() {
        match fs::read_to_string(&cargo_path) {
            Ok(content) => {
                let deps = parse_cargo_toml(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "Rust".to_string(),
                        package_manager: "cargo".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read Cargo.toml: {}", e),
        }
    }

    // Check for requirements.txt
    let req_path = repo_path.join("requirements.txt");
    if req_path.exists() {
        match fs::read_to_string(&req_path) {
            Ok(content) => {
                let deps = parse_requirements_txt(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "Python".to_string(),
                        package_manager: "pip".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read requirements.txt: {}", e),
        }
    }

    // Check for package.json
    let pkg_path = repo_path.join("package.json");
    if pkg_path.exists() {
        match fs::read_to_string(&pkg_path) {
            Ok(content) => {
                let deps = parse_package_json(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "JavaScript/TypeScript".to_string(),
                        package_manager: "npm".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read package.json: {}", e),
        }
    }

    // Check for CMakeLists.txt
    let cmake_path = repo_path.join("CMakeLists.txt");
    if cmake_path.exists() {
        match fs::read_to_string(&cmake_path) {
            Ok(content) => {
                let deps = parse_cmake_lists(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "C/C++".to_string(),
                        package_manager: "cmake".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read CMakeLists.txt: {}", e),
        }
    }

    // Check for go.mod
    let gomod_path = repo_path.join("go.mod");
    if gomod_path.exists() {
        match fs::read_to_string(&gomod_path) {
            Ok(content) => {
                let deps = parse_go_mod(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "Go".to_string(),
                        package_manager: "go modules".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read go.mod: {}", e),
        }
    }

    // Check for build.gradle
    let gradle_path = repo_path.join("build.gradle");
    if gradle_path.exists() {
        match fs::read_to_string(&gradle_path) {
            Ok(content) => {
                let deps = parse_build_gradle(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "Java/Kotlin".to_string(),
                        package_manager: "gradle".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read build.gradle: {}", e),
        }
    }

    // Check for pom.xml
    let pom_path = repo_path.join("pom.xml");
    if pom_path.exists() {
        match fs::read_to_string(&pom_path) {
            Ok(content) => {
                let deps = parse_pom_xml(&content);
                if !deps.is_empty() {
                    results.push(DepEntry {
                        language: "Java".to_string(),
                        package_manager: "maven".to_string(),
                        dependencies: deps,
                    });
                }
            }
            Err(e) => eprintln!("Warning: Could not read pom.xml: {}", e),
        }
    }

    // Output JSON to stdout
    match serde_json::to_string_pretty(&results) {
        Ok(json) => println!("{}", json),
        Err(e) => {
            eprintln!("Error: Failed to serialize JSON: {}", e);
            std::process::exit(1);
        }
    }
}
