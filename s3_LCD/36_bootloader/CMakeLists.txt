# For more information about build system see
# https://docs.espressif.com/projects/esp-idf/en/latest/api-guides/build-system.html
# The following five lines of boilerplate have to be in your project's
# CMakeLists in this exact order for cmake to work correctly
cmake_minimum_required(VERSION 3.5)

# Ensure IDF_PATH is set or try common install locations so include can find project.cmake
if(NOT DEFINED ENV{IDF_PATH})
  if(EXISTS "$ENV{HOME}/esp/esp-idf")
	set(ENV{IDF_PATH} "$ENV{HOME}/esp/esp-idf")
  elseif(EXISTS "C:/esp-idf" OR EXISTS "C:/esp/esp-idf" OR EXISTS "C:/ESP-IDF")
	if(EXISTS "C:/esp-idf")
	  set(ENV{IDF_PATH} "C:/esp-idf")
	elseif(EXISTS "C:/esp/esp-idf")
	  set(ENV{IDF_PATH} "C:/esp/esp-idf")
	else()
	  set(ENV{IDF_PATH} "C:/ESP-IDF")
	endif()
  else()
	message(FATAL_ERROR "IDF_PATH environment variable is not set and esp-idf was not found in common locations; please set IDF_PATH to your esp-idf directory.")
  endif()
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(bootloader)