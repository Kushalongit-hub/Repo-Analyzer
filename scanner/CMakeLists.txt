cmake_minimum_required(VERSION 3.10)
project(scanner)

set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(scanner scanner.cpp)

if(WIN32)
    target_link_libraries(scanner)
else()
    target_link_libraries(scanner)
endif()
