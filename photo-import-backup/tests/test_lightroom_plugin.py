import ctypes
import ctypes.util
import json
import unittest
from pathlib import Path
import test_lrc_bridge


def execute_lua(code):
    try:
        from lupa.lua51 import LuaRuntime
    except ImportError:
        path=ctypes.util.find_library('lua5.4')
        if not path:raise RuntimeError('Lua 5.4 library or lupa is required for plugin verification')
        lib=ctypes.CDLL(path)
        lib.luaL_newstate.restype=ctypes.c_void_p
        lib.luaL_openlibs.argtypes=[ctypes.c_void_p]
        lib.luaL_loadstring.argtypes=[ctypes.c_void_p,ctypes.c_char_p];lib.luaL_loadstring.restype=ctypes.c_int
        lib.lua_pcallk.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_longlong,ctypes.c_void_p];lib.lua_pcallk.restype=ctypes.c_int
        lib.lua_tolstring.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p];lib.lua_tolstring.restype=ctypes.c_char_p
        lib.lua_close.argtypes=[ctypes.c_void_p]
        state=lib.luaL_newstate();lib.luaL_openlibs(state)
        try:
            status=lib.luaL_loadstring(state,code.encode())
            if not status:status=lib.lua_pcallk(state,0,0,0,0,None)
            if status:raise AssertionError(lib.lua_tolstring(state,-1,None).decode())
        finally:lib.lua_close(state)
    else:
        LuaRuntime().execute(code)


class PluginTests(unittest.TestCase):
    def test_all_lua_syntax_and_simulated_pipeline_from_actual_tps_marker(self):
        fixture=test_lrc_bridge.BridgeTests();fixture.setUp()
        try:
            manifest=fixture.run_job()
            plugin=(Path(__file__).resolve().parents[1]/'TPSPhotoImportConnect.lrplugin').as_posix()
            quote=lambda x:json.dumps(x,ensure_ascii=False)
            names=[x['renamed'] for x in manifest['selected_files']]
            prefix='PLUGIN_DIR='+quote(plugin)+';package.path=PLUGIN_DIR.."/?.lua;"..package.path\n'
            prefix+='EVENT='+quote(manifest['folder_name'])+'\n'
            prefix+='NAMES={'+','.join(map(quote,names))+'}\n'
            prefix+='READY_BODY='+quote(Path(manifest['lightroom']['marker']).read_text().replace('TPS-IMPORT-LRC-1','TPS-THREE-LRC-1'))+'\n'
            syntax='\n'.join('assert(loadfile('+quote(f.as_posix())+'))' for f in Path(plugin).glob('*.lua'))
            execute_lua(prefix+syntax+'\n'+(Path(__file__).parent/'lua_harness.lua').read_text())
        finally:fixture.tearDown()


if __name__=='__main__':unittest.main()
