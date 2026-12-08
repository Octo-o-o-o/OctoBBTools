cmake_minimum_required(VERSION 3.20)
project(octobbtools LANGUAGES CXX)

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/arm/o.le-v7-g")

include(BB10Qt4)
qt4_wrap_cpp(MOC_SOURCES src/i18n.h src/toolscontroller.h src/voicecontroller.h src/supportcontroller.h)
add_executable(octobbtools
    src/main.cpp
    src/i18n.cpp
    src/toolscontroller.cpp
    src/voicecontroller.cpp
    src/supportcontroller.cpp
    ${MOC_SOURCES})
target_include_directories(octobbtools PRIVATE src)
target_link_libraries(octobbtools PRIVATE
    bbcascades bbcascadespickers bbdata bbsystem
    QtDeclarative QtScript QtSvg QtSql sqlite3 z QtXmlPatterns
    QtGui QtNetwork socket QtCore crypto)
set_target_properties(octobbtools PROPERTIES COMPILE_FLAGS "-O2" LINK_FLAGS "-s")
