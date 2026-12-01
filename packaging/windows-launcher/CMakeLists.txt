cmake_minimum_required(VERSION 3.20)
project(EstudioLauncher LANGUAGES CXX)

add_executable(EstudioLauncher WIN32 launcher.cpp)
target_compile_features(EstudioLauncher PRIVATE cxx_std_17)
target_compile_definitions(EstudioLauncher PRIVATE UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN)
set_property(TARGET EstudioLauncher PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
target_link_libraries(EstudioLauncher PRIVATE ole32 oleaut32 shell32 user32 uuid)
