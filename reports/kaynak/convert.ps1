param([string]$Src, [string]$WidthFile, [string]$OutBase)
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject Word.Application
$app.Visible = $false
$app.DisplayAlerts = 0
try {
  $d = $app.Documents.Open($Src, $false, $true)
  $d.ActiveWindow.View.Type = 3
  $ps = $d.PageSetup
  $ps.PageWidth = 595.3; $ps.PageHeight = 841.9
  $ps.TopMargin = 62; $ps.BottomMargin = 62; $ps.LeftMargin = 62; $ps.RightMargin = 62
  $tw = 595.3 - 124
  $Widths = Get-Content $WidthFile
  $ti = 0
  foreach ($t in $d.Tables) {
    $pcts = $Widths[$ti].Split(','); $ti++
    $t.AllowAutoFit = $false
    $t.Rows.LeftIndent = 0
    for ($c = 1; $c -le $t.Columns.Count; $c++) {
      $wd = $tw * [double]$pcts[$c-1] / 100
      $col = $t.Columns.Item($c); $col.PreferredWidthType = 3; $col.PreferredWidth = $wd; $col.Width = $wd
    }
    $t.Rows.AllowBreakAcrossPages = 0
    $t.Rows.Item(1).HeadingFormat = -1
    $t.Range.ParagraphFormat.SpaceAfter = 0
    $t.Range.ParagraphFormat.LineSpacingRule = 0
  }
  $sec = $d.Sections.Item(1)
  [void]$sec.Footers.Item(1).PageNumbers.Add(1, $true)
  "PAGES=$($d.ComputeStatistics(2))"
  $d.SaveAs2($OutBase + '.docx', 16)
  $d.SaveAs2($OutBase + '.pdf', 17)
  $d.Close($false)
} finally { $app.Quit() }
