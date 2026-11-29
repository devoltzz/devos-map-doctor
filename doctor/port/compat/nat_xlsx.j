//@REQUER out/xlsx_tabela.j

function DzXlsxOpen takes string filePath returns integer
    call DBX_carrega()
    return DBX_documento(filePath)
endfunction

function DzXlsxClose takes integer docHandle returns boolean
    return docHandle>0
endfunction

function DBX_le takes integer docHandle, string sheetName, integer row, integer column returns string
    local integer a=DBX_aba(docHandle, sheetName)
    if a==0 or row<1 or column<1 or column>=DBX_COLS then
        return ""
    endif
    if not HaveSavedString(DBX_ht, DBX_chave(docHandle, a), row*DBX_COLS+column) then
        return ""
    endif
    return LoadStr(DBX_ht, DBX_chave(docHandle, a), row*DBX_COLS+column)
endfunction

function DzXlsxWorksheetGetCellString takes integer docHandle, string sheetName, integer row, integer column returns string
    return DBX_le(docHandle, sheetName, row, column)
endfunction

function DzXlsxWorksheetGetCellInteger takes integer docHandle, string sheetName, integer row, integer column returns integer
    return S2I(DBX_le(docHandle, sheetName, row, column))
endfunction

function DzXlsxWorksheetGetCellFloat takes integer docHandle, string sheetName, integer row, integer column returns real
    return S2R(DBX_le(docHandle, sheetName, row, column))
endfunction

function DzXlsxWorksheetGetCellBoolean takes integer docHandle, string sheetName, integer row, integer column returns boolean
    local string s=StringCase(DBX_le(docHandle, sheetName, row, column), false)
    return s=="1" or s=="true"
endfunction

function DzXlsxWorksheetGetCellType takes integer docHandle, string sheetName, integer row, integer column returns integer
    local integer a=DBX_aba(docHandle, sheetName)
    if a==0 or row<1 or column<1 or column>=DBX_COLS then
        return 0
    endif
    return LoadInteger(DBX_ht, -DBX_chave(docHandle, a), row*DBX_COLS+column)
endfunction

function DzXlsxWorksheetGetRowCount takes integer docHandle, string sheetName returns integer
    return DBX_linhas(docHandle, DBX_aba(docHandle, sheetName))
endfunction

function DzXlsxWorksheetGetColumnCount takes integer docHandle, string sheetName returns integer
    return DBX_colunas(docHandle, DBX_aba(docHandle, sheetName))
endfunction
