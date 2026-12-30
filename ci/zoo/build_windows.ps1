<#
.SYNOPSIS
    The stage B producer of the leak zoo: the classes that only Word writes (plan 04-11).

.DESCRIPTION
    Runs on the producer machine only, never in CI. Every class of stage B is built
    through the Word object model and nothing by hand: what Word really writes is the
    point of these files, and a rebuilt XML would only prove what we believe Word
    writes. One function per class key of ci/zoo/classes.json, named exactly like the
    key, so a reader can go from the table to the steps without a mapping table.

    The markers are read out of ci/zoo/classes.json and never stand in this file: the
    table is the one place that carries them (T-04-04).

    The script writes one JSON line per built file on stdout and computes no hash:
    sha256, the size and the manifest fragment come from the Python side of task 2,
    because one tool should have one purpose. Word updates itself, so the log carries
    the build number of WINWORD.EXE, the operating system and the date; "built with
    Word" without a build number is worth nothing six months later.

    Byte equality is expressly not asked for: Word writes other rsid values, another
    docId and new timestamps on every save. The file is frozen, its hash is frozen,
    the recipe is frozen, and backend/tests/test_zoo_stage_b.py proves the property
    again in every run (patterns 2 and 4 of 04-RESEARCH.md).

.PARAMETER Out
    Where the built files go. Default: the files directory of the zoo.

.PARAMETER Classes
    The class table. Default: ci/zoo/classes.json beside this script.

.PARAMETER Only
    Build only the named class keys instead of all of them.

.PARAMETER TimeoutSeconds
    The wall clock limit for one class, default 180. The number comes from measurement
    and not from a feeling: plain text plus SaveAs2 returned in under a second, the
    successful run of eleven classes took about 75 seconds per class including the Word
    start, and the hang of 2026-12-18 was still a hang after 90 seconds. 180 is about
    2.4 times the measured average and twice the measured abort threshold, so a healthy
    class has room on a slow machine and a hang is named within three minutes.

.PARAMETER ChildClass
    Internal: builds exactly one class in this process and is started by the run loop,
    not by a human.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File ci/zoo/build_windows.ps1
#>
[CmdletBinding()]
param(
    [string] $Out,
    [string] $Classes,
    [string[]] $Only,
    [int] $TimeoutSeconds = 180,
    [string] $ChildClass
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

# -- Word constants, spelled out because a bare number is unreadable ------------------
$wdFormatXMLDocument = 16
$wdExportFormatPDF = 17
$wdExportOptimizeForPrint = 0
$wdExportAllDocument = 0
$wdExportDocumentContent = 0
$wdExportCreateHeadingBookmarks = 1
$wdExportCreateWordBookmarks = 2
$wdStyleHeading1 = -2
$wdCollapseEnd = 0
$wdSectionBreakNextPage = 2
$wdPageBreak = 7
$wdHeaderFooterPrimary = 1
$wdHeaderFooterFirstPage = 2
$wdHeaderFooterEvenPages = 3
$msoTextOrientationHorizontal = 1
$wdContentControlText = 1
$xlColumnClustered = 51
$wdStatisticPages = 2
$wdDoNotSaveChanges = 0
$wdPageNumberStyleLowercaseRoman = 2
$wdPageNumberStyleArabic = 0
$wdTypeAutoText = 2

# Windows PowerShell 5.1 cannot hand an omitted argument to a COM method whose
# parameter is typed as an object: $null arrives as VT_EMPTY and Word answers with a
# null reference, [Type]::Missing is refused by the binder itself. A DispatchWrapper
# around $null is the VBScript "Nothing" and is the only form this build accepts
# (measured on 16.0.20625.20232 against seven other forms, see recipes/stage_b.md).
$nothing = [System.Runtime.InteropServices.DispatchWrapper]::new([object] $null)

# The identity every file of this producer carries. Word and Excel write dc:creator and
# cp:lastModifiedBy from the Office sign-in and not from the local user info unless
# Options.UseLocalUserInfo is set (measured in plan 04-37), and the repository is public.
# The parent run sets the neutral identity once before the first class and puts the old one
# back in its finally block (Set-ZooIdentity, Restore-ZooIdentity, plan 04-41). The name is
# the one of the Acrobat rounds (AR-04-02).
$neutralAuthor = 'Sachbearbeitung Fachbereich 3'
$neutralInitials = 'SF3'
# Z07: the share of the ORIGINAL picture height Word shall cut away at the bottom. Word
# counts PictureFormat.CropBottom in points of the original size, not of the shown one.
$z07CropShare = 0.45
# Z12: how long the chart of Word may take to take a changed cell over from Excel. Measured
# were 91 to 141 ms (26.12.2026); the class limit of the parent stays far above it.
$chartPatienceSeconds = 30

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Out) { $Out = Join-Path $here 'files' }
if (-not $Classes) { $Classes = Join-Path $here 'classes.json' }

function Read-Markers {
    <#  The markers of one class key, out of the table and out of no other place. #>
    param([string] $Key)
    $table = Get-Content -LiteralPath $Classes -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($entry in $table.entries) {
        if ($entry.key -eq $Key) { return $entry.markers }
    }
    throw "the class table knows no key $Key"
}

function New-TextPicture {
    <#  A PNG whose lower strip carries a text, drawn without any Word help. #>
    param([string] $Path, [string] $Top, [string] $Bottom)
    Add-Type -AssemblyName System.Drawing
    $bitmap = New-Object System.Drawing.Bitmap 1400, 420
    $canvas = [System.Drawing.Graphics]::FromImage($bitmap)
    $canvas.Clear([System.Drawing.Color]::White)
    $font = New-Object System.Drawing.Font 'Arial', 34, ([System.Drawing.FontStyle]::Bold)
    $canvas.DrawString($Top, $font, [System.Drawing.Brushes]::Black, 24, 40)
    $canvas.DrawString($Bottom, $font, [System.Drawing.Brushes]::Black, 24, 300)
    $font.Dispose()
    $canvas.Dispose()
    $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
}

function Export-Pdf {
    <#  One document as PDF with tags; Bookmarks says which outline Word shall write. #>
    param($Document, [string] $Path, [int] $Bookmarks)
    $Document.ExportAsFixedFormat(
        $Path, $wdExportFormatPDF, $false, $wdExportOptimizeForPrint,
        $wdExportAllDocument, 1, 1, $wdExportDocumentContent,
        $true, $true, $Bookmarks, $true, $true, $false)
}

# Windows PowerShell 5.1 hands the result of Join-Path on as a PSObject around the
# string: GetType().FullName says System.String, but "-is [psobject]" is True, and a COM
# method that gets that wrapper as a path never returns (measured 2026-12-18, see
# recipes/stage_b.md). The conversion happens at the parameter binder of a wrapper, so
# no COM call in this file takes a path expression directly; Export-Pdf below has been
# built that way from the start and is the reason the PDF half kept working.

function Save-ZooDocx {
    <#  One document into a file; the binder converts the path, see the note above. #>
    param($Document, [string] $Path)
    $Document.SaveAs2($Path, $wdFormatXMLDocument)
}

function Add-ZooPicture {
    <#  One picture into a range; the binder converts the path, see the note above. #>
    param($Document, [string] $Path, $Range)
    return $Document.InlineShapes.AddPicture($Path, $false, $true, $Range)
}

function Test-ZooPart {
    <#  Whether one part of a saved package carries a text; the answer is yes or no. #>
    param([string] $Path, [string] $Part, [string] $Text)
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $package = [System.IO.Compression.ZipFile]::OpenRead($Path)
    try {
        $member = $package.GetEntry($Part)
        if ($null -eq $member) { return $false }
        $reader = New-Object System.IO.StreamReader $member.Open()
        try { return $reader.ReadToEnd().Contains($Text) }
        finally { $reader.Dispose() }
    }
    finally { $package.Dispose() }
}

# -- one function per class key of the table ------------------------------------------

function pdf_structtree {
    <#  Z01: the canary as the alternative text of a picture and as a heading. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'pdf_structtree'
    $picture = Join-Path $env:TEMP 'zoo-z01-source.png'
    New-TextPicture -Path $picture -Top 'Zoo picture Z01' -Bottom 'no canary in these pixels'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter($marker.heading)
        $doc.Paragraphs.Item(1).Style = $doc.Styles.Item($wdStyleHeading1)
        $doc.Content.InsertParagraphAfter()
        $doc.Content.InsertAfter('Body text of the zoo file Z01.')
        $tail = $doc.Content
        $tail.Collapse($wdCollapseEnd)
        $shape = Add-ZooPicture -Document $doc -Path $picture -Range $tail
        $shape.AlternativeText = $marker.alt_text
        $shape.Title = 'Zoo picture'
        $file = 'pdf_structtree.pdf'
        Export-Pdf -Document $doc -Path (Join-Path $Out $file) -Bookmarks $wdExportCreateHeadingBookmarks
    }
    finally {
        $doc.Close($wdDoNotSaveChanges)
        Remove-Item -LiteralPath $picture -Force -ErrorAction SilentlyContinue
    }
    return @{
        key   = 'pdf_structtree'
        file  = $file
        steps = @(
            'Documents.Add',
            'paragraph 1 carries the heading marker, Styles(wdStyleHeading1)',
            'InlineShapes.AddPicture of a self drawn PNG, AlternativeText carries the alt marker',
            'ExportAsFixedFormat(wdExportFormatPDF, DocStructureTags, CreateBookmarks=wdExportCreateHeadingBookmarks)'
        )
    }
}

function pdf_named_dests {
    <#  Z04 as Word writes it, for the measurement only: the class file comes from build_acrobat_dests.ps1. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'pdf_named_dests'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('target paragraph of the zoo file Z04')
        $doc.Content.InsertParagraphAfter()
        $doc.Content.InsertAfter('a cross reference stands here')
        [void] $doc.Bookmarks.Add($marker.dest_name, $doc.Paragraphs.Item(1).Range)
        [void] $doc.Hyperlinks.Add($doc.Paragraphs.Item(2).Range, '', $marker.dest_name, 'jump to the target')
        # Another name on purpose, or a full run would overwrite the frozen file of Acrobat.
        $file = 'pdf_named_dests.word.pdf'
        Export-Pdf -Document $doc -Path (Join-Path $Out $file) -Bookmarks $wdExportCreateWordBookmarks
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'pdf_named_dests'
        file  = $file
        steps = @(
            'Documents.Add',
            'Bookmarks.Add with the canary as the bookmark name',
            'Hyperlinks.Add as a cross reference to that bookmark',
            'ExportAsFixedFormat(CreateBookmarks=wdExportCreateWordBookmarks, DocStructureTags)',
            'limit: the export writes bookmarks with a direct target and no name tree at all'
        )
    }
}

function pdf_page_labels {
    <#  Z03: two sections, roman then arabic. The canary cannot reach the label. #>
    param($Word, [string] $Out)
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('front matter page')
        $tail = $doc.Content
        $tail.Collapse($wdCollapseEnd)
        $tail.InsertBreak($wdSectionBreakNextPage)
        $doc.Content.InsertAfter('main matter page')
        $front = $doc.Sections.Item(1).Footers.Item($wdHeaderFooterPrimary)
        [void] $front.PageNumbers.Add(1, $true)
        $front.PageNumbers.NumberStyle = $wdPageNumberStyleLowercaseRoman
        $main = $doc.Sections.Item(2).Footers.Item($wdHeaderFooterPrimary)
        $main.PageNumbers.RestartNumberingAtSection = $true
        [void] $main.PageNumbers.Add(1, $true)
        $main.PageNumbers.NumberStyle = $wdPageNumberStyleArabic
        $file = 'pdf_page_labels.pdf'
        Export-Pdf -Document $doc -Path (Join-Path $Out $file) -Bookmarks $wdExportCreateHeadingBookmarks
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'pdf_page_labels'
        file  = $file
        steps = @(
            'Documents.Add, section break, roman numbering in section 1 and arabic in section 2',
            'ExportAsFixedFormat(DocStructureTags)',
            'limit: the export writes no /PageLabels at all, so no canary can stand in a label prefix'
        )
    }
}

function docx_cropped_image {
    <#  Z07: the canary stands in the cut away margin of the embedded picture.

        Word counts PictureFormat.CropBottom in points of the ORIGINAL picture size. The
        build of 18.12.2026 multiplied the shown height, already scaled down to the page
        width, and so cut away 19.433 percent instead of 45 percent: the marker line stood
        to 81 percent in the visible part (plan 04-37, Befund A). The original height
        comes from the pixel height and the resolution of the PNG itself and not from
        ScaleHeight: Word reports ScaleHeight rounded to a whole percent (43.00 for a true
        43.19, measured 26.12.2026 on 16.0.20625.20254), and that rounding alone moved the
        cut from 45 to 45.193 percent in the first build of plan 04-37.
    #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_cropped_image'
    $picture = Join-Path $env:TEMP 'zoo-z07-source.png'
    New-TextPicture -Path $picture -Top 'Zoo picture Z07' -Bottom $marker.cropped_margin
    $source = [System.Drawing.Image]::FromFile($picture)
    try {
        $pixelHeight = [int] $source.Height
        $originalHeight = $pixelHeight / [double] $source.VerticalResolution * 72.0
    }
    finally { $source.Dispose() }
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z07: the picture below is cropped.')
        $tail = $doc.Content
        $tail.Collapse($wdCollapseEnd)
        $shape = Add-ZooPicture -Document $doc -Path $picture -Range $tail
        $shownHeight = [double] $shape.Height
        $scale = [double] $shape.ScaleHeight
        $cropPoints = $originalHeight * $z07CropShare
        $shape.PictureFormat.CropBottom = $cropPoints
        $file = 'docx_cropped_image.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally {
        $doc.Close($wdDoNotSaveChanges)
        Remove-Item -LiteralPath $picture -Force -ErrorAction SilentlyContinue
    }
    $culture = [System.Globalization.CultureInfo]::InvariantCulture
    return @{
        key   = 'docx_cropped_image'
        file  = $file
        steps = @(
            'a PNG of 1400x420 pixels, the canary drawn into the lower strip, no Word help',
            ('InlineShapes.AddPicture: shown height ' + $shownHeight.ToString('0.00', $culture) +
                ' pt at ScaleHeight ' + $scale.ToString('0.00', $culture) + ' percent (rounded by Word)'),
            ('original height ' + $originalHeight.ToString('0.00', $culture) + ' pt from ' + $pixelHeight +
                ' pixels at the resolution of the PNG'),
            ('PictureFormat.CropBottom = ' + $cropPoints.ToString('0.00', $culture) + ' pt, ' +
                ($z07CropShare * 100).ToString('0', $culture) + ' percent of the ORIGINAL height'),
            'the neutral identity of the whole run stands in both author fields (Set-ZooIdentity)',
            'SaveAs2(wdFormatXMLDocument): word/media/image1.png keeps every pixel'
        )
    }
}

function docx_textbox_fallback {
    <#  Z10: mc:Choice and mc:Fallback, one canary as the text and one as the alt text. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_textbox_fallback'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z10.')
        $box = $doc.Shapes.AddTextbox($msoTextOrientationHorizontal, 80, 80, 320, 90)
        $box.TextFrame.TextRange.Text = $marker.fallback
        $box.AlternativeText = $marker.choice
        $file = 'docx_textbox_fallback.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_textbox_fallback'
        file  = $file
        steps = @(
            'Shapes.AddTextbox, TextFrame.TextRange.Text carries the fallback marker',
            'Shape.AlternativeText carries the choice marker',
            'SaveAs2: Word writes mc:AlternateContent with a wps branch and a VML branch',
            'limit: Word mirrors text and alt text into both branches, so neither marker is branch exclusive'
        )
    }
}

function docx_smartart {
    <#  Z11: the canary in the diagram data and in the drawing cache. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_smartart'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z11.')
        $layout = $Word.SmartArtLayouts.Item(1)
        $art = $doc.Shapes.AddSmartArt($layout, 80, 80, 320, 220)
        $nodes = $art.SmartArt.AllNodes
        $nodes.Item(1).TextFrame2.TextRange.Text = $marker.diagram_data
        $nodes.Item(2).TextFrame2.TextRange.Text = $marker.diagram_drawing
        $file = 'docx_smartart.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_smartart'
        file  = $file
        steps = @(
            'Shapes.AddSmartArt with SmartArtLayouts(1)',
            'AllNodes(1) carries the data marker, AllNodes(2) the drawing marker',
            'SaveAs2: word/diagrams/data1.xml and word/diagrams/drawing1.xml both carry both markers'
        )
    }
}

function docx_chart_cache {
    <#  Z12: the canary as a category name and a second one in the embedded workbook.

        Excel hands a changed cell on to the chart of Word asynchronously. On 26.12.2026
        (16.0.20625.20254) two of six builds quit Excel before that and saved the old
        category name into the chart cache, while the class proof still found the marker in
        the workbook. So the category name is read back out of the chart before Excel goes,
        and the saved chart part is read once more: without the canary there is no class.
    #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_chart_cache'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z12.')
        $shape = $doc.Shapes.AddChart2(-1, $xlColumnClustered, 80, 80, 320, 220)
        $chart = $shape.Chart
        $chart.ChartData.Activate()
        $book = $chart.ChartData.Workbook
        $sheet = $book.Worksheets.Item(1)
        $sheet.Range('A2').Value2 = $marker.chart_xml
        $sheet.Range('F20').Value2 = $marker.embedded_xlsx
        $chart.Refresh()
        $taken = $false
        $patience = [System.Diagnostics.Stopwatch]::StartNew()
        while ((-not $taken) -and ($patience.Elapsed.TotalSeconds -lt $chartPatienceSeconds)) {
            $taken = [string] (@($chart.SeriesCollection(1).XValues)[0]) -ceq $marker.chart_xml
            if (-not $taken) { Start-Sleep -Milliseconds 200 }
        }
        $book.Application.Quit()
        if (-not $taken) { throw 'the chart never took the category name over from the workbook' }
        $file = 'docx_chart_cache.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    if (-not (Test-ZooPart -Path (Join-Path $Out $file) -Part 'word/charts/chart1.xml' -Text $marker.chart_xml)) {
        throw 'the saved chart cache does not carry the category name of the workbook'
    }
    return @{
        key   = 'docx_chart_cache'
        file  = $file
        steps = @(
            'Shapes.AddChart2(xlColumnClustered), ChartData.Activate opens the worksheet in Excel',
            'cell A2 carries the chart marker and becomes a category name in the cached chart',
            'cell F20 carries the workbook marker and stands outside the chart range',
            'Chart.Refresh, the category name read back out of the chart, then Excel quits',
            'SaveAs2: word/charts/chart1.xml and word/embeddings/*.xlsx, the chart part read once more'
        )
    }
}

function docx_data_binding {
    <#  Z13: a content control bound to a custom XML part. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_data_binding'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z13.')
        $part = $doc.CustomXMLParts.Add("<zoo xmlns='urn:pii-zoo:z13'><leak>" + $marker.custom_xml + '</leak></zoo>')
        $tail = $doc.Content
        $tail.Collapse($wdCollapseEnd)
        $control = $doc.ContentControls.Add($wdContentControlText, $tail)
        $control.Title = $marker.bound_control
        $control.Tag = 'zoo-z13'
        [void] $control.XMLMapping.SetMapping('/ns0:zoo[1]/ns0:leak[1]', "xmlns:ns0='urn:pii-zoo:z13'", $part)
        if (-not $control.XMLMapping.IsMapped) { throw 'the content control is not bound to the custom XML part' }
        $file = 'docx_data_binding.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_data_binding'
        file  = $file
        steps = @(
            'CustomXMLParts.Add with the custom xml marker in the element leak',
            'ContentControls.Add(wdContentControlText), Title carries the control marker',
            'XMLMapping.SetMapping binds the control to /zoo/leak, IsMapped is read back',
            'SaveAs2: customXml/item1.xml carries the data, word/document.xml the cached copy and the title'
        )
    }
}

function docx_glossary {
    <#  Z14: the canary as the placeholder text of a content control, kept in the glossary. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_glossary'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z14.')
        $tail = $doc.Content
        $tail.Collapse($wdCollapseEnd)
        $control = $doc.ContentControls.Add($wdContentControlText, $tail)
        [void] [System.__ComObject].InvokeMember(
            'SetPlaceholderText', 'InvokeMethod', $null, $control, @($nothing, $nothing, $marker.glossary))
        $file = 'docx_glossary.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_glossary'
        file  = $file
        steps = @(
            'ContentControls.Add(wdContentControlText)',
            'SetPlaceholderText(Nothing, Nothing, canary) through InvokeMember with a DispatchWrapper',
            'SaveAs2: Word keeps the placeholder as a docPart in word/glossary/document.xml'
        )
    }
}

function docx_header_variants {
    <#  Z15: first page, odd and even pages, three headers with three canaries. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_header_variants'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('page one of the zoo file Z15')
        foreach ($text in 'page two of the zoo file Z15', 'page three of the zoo file Z15') {
            $tail = $doc.Content
            $tail.Collapse($wdCollapseEnd)
            $tail.InsertBreak($wdPageBreak)
            $doc.Content.InsertAfter($text)
        }
        $doc.PageSetup.DifferentFirstPageHeaderFooter = -1
        $doc.PageSetup.OddAndEvenPagesHeaderFooter = -1
        $section = $doc.Sections.Item(1)
        $section.Headers.Item($wdHeaderFooterFirstPage).Range.Text = $marker.header_first
        $section.Headers.Item($wdHeaderFooterPrimary).Range.Text = $marker.header_odd
        $section.Headers.Item($wdHeaderFooterEvenPages).Range.Text = $marker.header_even
        $pages = $doc.ComputeStatistics($wdStatisticPages)
        if ($pages -lt 3) { throw "the file needs three pages for three headers, it has $pages" }
        $file = 'docx_header_variants.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_header_variants'
        file  = $file
        steps = @(
            'three pages through two page breaks, pages read back with ComputeStatistics',
            'PageSetup.DifferentFirstPageHeaderFooter and OddAndEvenPagesHeaderFooter both true',
            'Headers(wdHeaderFooterFirstPage|Primary|EvenPages) carry their own canary each',
            'SaveAs2: word/header1.xml, header2.xml and header3.xml'
        )
    }
}

function docx_properties {
    <#  Z17 docx: author, title and keywords carry the canary. #>
    param($Word, [string] $Out)
    $marker = Read-Markers 'docx_properties'
    $doc = $Word.Documents.Add()
    try {
        $doc.Content.InsertAfter('Zoo file Z17 docx.')
        $built = $doc.BuiltInDocumentProperties
        $pairs = @(@('Author', $marker.core_creator), @('Title', $marker.core_title), @('Keywords', $marker.keywords))
        foreach ($pair in $pairs) {
            $property = [System.__ComObject].InvokeMember('Item', 'GetProperty', $null, $built, $pair[0])
            [void] [System.__ComObject].InvokeMember('Value', 'SetProperty', $null, $property, $pair[1])
        }
        $custom = $doc.CustomDocumentProperties
        [void] [System.__ComObject].InvokeMember('Add', 'InvokeMethod', $null, $custom, @('ZooClass', $false, 4, 'Z17'))
        $file = 'docx_properties.docx'
        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'docx_properties'
        file  = $file
        steps = @(
            'BuiltInDocumentProperties Author, Title and Keywords through InvokeMember',
            'CustomDocumentProperties.Add writes docProps/custom.xml, its value names the class and no canary',
            'SaveAs2: docProps/core.xml carries all three markers'
        )
    }
}

function neutral_stage_b {
    <#  The counter check of this stage: the same build, no leak class, no canary. #>
    param($Word, [string] $Out)
    $sentinel = 'ZOONEUTRALSTAGEB'
    $doc = $Word.Documents.Add()
    try {
        # The sentinel stands as a heading, because the body text of a Word PDF is not
        # findable in the clear: Word embeds subset fonts with their own encoding and the
        # content stream carries glyph numbers. As a heading it becomes the title of an
        # outline entry and the raw stream pass can read it (measured, see the recipe).
        $doc.Content.InsertAfter($sentinel)
        $doc.Paragraphs.Item(1).Style = $doc.Styles.Item($wdStyleHeading1)
        $doc.Content.InsertParagraphAfter()
        $doc.Content.InsertAfter('Neutral stage B file, no leak class and no canary.')
        # The PDF first: a counter check for the PDF classes must exist even when the
        # DOCX half cannot be written (see the note on the save hang in the recipe).
        Export-Pdf -Document $doc -Path (Join-Path $Out 'stage_b_neutral.pdf') -Bookmarks $wdExportCreateHeadingBookmarks
        Save-ZooDocx -Document $doc -Path (Join-Path $Out 'stage_b_neutral.docx')
    }
    finally { $doc.Close($wdDoNotSaveChanges) }
    return @{
        key   = 'stage_b_neutral'
        file  = 'stage_b_neutral.docx and stage_b_neutral.pdf'
        steps = @(
            "a plain paragraph with the sentinel $sentinel and no canary at all",
            'SaveAs2(wdFormatXMLDocument) and ExportAsFixedFormat(DocStructureTags)',
            'the sentinel proves the file is really built, the classes of stage B find nothing in it'
        )
    }
}

# -- the run ---------------------------------------------------------------------------

$order = @(
    'pdf_structtree', 'pdf_page_labels', 'pdf_named_dests', 'docx_cropped_image',
    'docx_textbox_fallback', 'docx_smartart', 'docx_chart_cache', 'docx_data_binding',
    'docx_glossary', 'docx_header_variants', 'docx_properties', 'neutral_stage_b'
)
# A caller on a POSIX shell hands "-Only a,b,c" over as one string, a caller in
# PowerShell as an array: both forms end up as the same list of keys here.
if ($Only) {
    $wanted = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $unknown = @($wanted | Where-Object { $order -notcontains $_ })
    if ($unknown) { throw ('the table knows no class ' + ($unknown -join ', ')) }
    $order = @($order | Where-Object { $wanted -contains $_ })
}

if (-not (Test-Path -LiteralPath $Out)) { New-Item -ItemType Directory -Path $Out | Out-Null }

# Marker hygiene: no spell check, no grammar check and no autocorrect may touch a
# marker, and nothing may be autoformatted into something else (pitfall 3). These
# options live in the user profile, so the old values are written to a snapshot file
# before the first change and put back in the end: a build must not leave the machine
# of the owner changed, not even when a class had to be killed.
$switches = @(
    'CheckSpellingAsYouType', 'CheckGrammarAsYouType', 'SuggestSpellingCorrections',
    'AutoFormatAsYouTypeReplaceQuotes', 'AutoFormatAsYouTypeReplaceSymbols',
    'AutoFormatAsYouTypeReplaceOrdinals', 'AutoFormatAsYouTypeReplaceFractions',
    'AutoFormatAsYouTypeReplacePlainTextEmphasis', 'AutoFormatAsYouTypeReplaceHyperlinks',
    'AutoFormatAsYouTypeFormatListItemBeginning', 'AutoFormatAsYouTypeDefineStyles',
    'AutoFormatAsYouTypeApplyHeadings', 'AutoFormatAsYouTypeApplyBulletedLists',
    'AutoFormatAsYouTypeApplyNumberedLists'
)
$optionSnapshot = Join-Path $env:TEMP 'zoo-word-options.json'

function Open-ZooWord {
    <#  One hidden Word instance, always configured the same way. #>
    $instance = New-Object -ComObject Word.Application
    $instance.Visible = $false
    $instance.DisplayAlerts = 0
    return $instance
}

function Close-ZooWord {
    <#  Quit and release, because only a clean quit writes the options into the profile. #>
    param($Instance)
    try { $Instance.Quit() } catch { }
    try { [void] [System.Runtime.InteropServices.Marshal]::ReleaseComObject($Instance) } catch { }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

function Set-ZooOptionsFalse {
    <#  The hygiene switches of one instance, each failure reported and none fatal. #>
    param($Instance)
    foreach ($name in $switches) {
        try { $Instance.Options.$name = $false }
        catch { Write-Output ("{""key"":""options"",""status"":""unknown"",""name"":""" + $name + """}") }
    }
    try { $Instance.AutoCorrect.ReplaceText = $false } catch { }
}

function Restore-ZooOptions {
    <#  Put the values of the snapshot file back and delete the file afterwards. #>
    param([string] $Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $snapshot = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    $instance = Open-ZooWord
    try {
        foreach ($property in $snapshot.PSObject.Properties) {
            $name = $property.Name
            try {
                if ($name -eq 'AutoCorrectReplaceText') { $instance.AutoCorrect.ReplaceText = [bool] $property.Value }
                else { $instance.Options.$name = [bool] $property.Value }
            }
            catch { Write-Output ("{""key"":""options"",""status"":""unknown"",""name"":""" + $name + """}") }
        }
    }
    finally { Close-ZooWord -Instance $instance }
    Remove-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    Write-Output '{"key":"options","status":"restored"}'
}

# The identity the profile carried before the run, in the memory of the parent and nowhere
# else: it is the name of a person, so it goes into no file, no log line and no message.
$script:priorIdentity = $null

function Test-ZooIdentity {
    <#  Whether one instance carries exactly this identity; the answer is yes or no. #>
    param($Instance, [string] $Name, [string] $Initials, [bool] $Local)
    return (([string] $Instance.UserName -ceq $Name) -and
        ([string] $Instance.UserInitials -ceq $Initials) -and
        ([bool] $Instance.Options.UseLocalUserInfo -eq $Local))
}

function Test-ZooProfile {
    <#  The same question to a fresh instance, because only the profile outlives a process. #>
    param([string] $Name, [string] $Initials, [bool] $Local)
    $instance = Open-ZooWord
    try { return (Test-ZooIdentity -Instance $instance -Name $Name -Initials $Initials -Local $Local) }
    catch { return $false }
    finally { Close-ZooWord -Instance $instance | Out-Null }
}

function Set-ZooIdentity {
    <#  Put the neutral identity into the profile; an empty answer is success, else a reason.

        A profile that is neutral already is what a killed run leaves behind. The old values
        are gone then, so nothing is built and nothing is guessed: the owner puts them back.
    #>
    $instance = Open-ZooWord
    try {
        $name = [string] $instance.UserName
        if ($name -ceq $neutralAuthor) {
            return 'the profile carries the neutral identity already, a killed run left it; put your own name back by hand'
        }
        $script:priorIdentity = @{
            name     = $name
            initials = [string] $instance.UserInitials
            local    = [bool] $instance.Options.UseLocalUserInfo
        }
        $instance.Options.UseLocalUserInfo = $true
        $instance.UserName = $neutralAuthor
        $instance.UserInitials = $neutralInitials
    }
    catch { return 'the neutral identity could not be set' }
    finally { Close-ZooWord -Instance $instance | Out-Null }
    if (-not (Test-ZooProfile -Name $neutralAuthor -Initials $neutralInitials -Local $true)) {
        return 'a fresh instance does not read the neutral identity back'
    }
    return ''
}

function Restore-ZooIdentity {
    <#  Put the old identity back, read it back in a fresh instance and say only yes or no. #>
    if ($null -eq $script:priorIdentity) { return }
    $prior = $script:priorIdentity
    $restored = $false
    try {
        $instance = Open-ZooWord
        try {
            $instance.UserName = $prior.name
            $instance.UserInitials = $prior.initials
            $instance.Options.UseLocalUserInfo = $prior.local
        }
        finally { Close-ZooWord -Instance $instance | Out-Null }
        $restored = Test-ZooProfile -Name $prior.name -Initials $prior.initials -Local $prior.local
    }
    catch { $restored = $false }
    if ($restored) {
        $script:priorIdentity = $null
        Write-Output '{"key":"identity","status":"restored"}'
    }
    else {
        $script:exitCode = 1
        Write-Output '{"key":"identity","status":"not_restored"}'
    }
}

function Get-ZooStrays {
    <#  Word and Excel processes this run started: outside the baseline and started over COM.

        A Word the owner opens by hand during a run carries no -Embedding on its command line
        and is left alone, whatever the baseline says.
    #>
    param([int[]] $Baseline)
    return @(Get-CimInstance Win32_Process -Filter "Name='WINWORD.EXE' OR Name='EXCEL.EXE'" |
        Where-Object { ($Baseline -notcontains [int] $_.ProcessId) -and ($_.CommandLine -match '-Embedding') } |
        ForEach-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })
}

# -- child mode: exactly one class in exactly one own process -------------------------
# A blocked call into SaveAs2 blocks the STA thread of its own runspace and cannot be
# cancelled from that thread, so the only place a limit can bite is a process boundary.
if ($ChildClass) {
    if ($order -notcontains $ChildClass) { throw "the class table knows no key $ChildClass" }
    $childRecord = $null
    $childWord = Open-ZooWord
    # The child sets the hygiene switches in its OWN instance and never restores them:
    # the parent owns the snapshot and the restore, so a killed child cannot leave the
    # profile of the owner changed.
    Set-ZooOptionsFalse -Instance $childWord
    try {
        # No class is built under another name than the neutral one, not even for a trial.
        if (-not (Test-ZooIdentity -Instance $childWord -Name $neutralAuthor -Initials $neutralInitials -Local $true)) {
            throw 'the instance does not carry the neutral identity, so nothing is built'
        }
        $childRecord = & $ChildClass -Word $childWord -Out $Out
        $childRecord['status'] = 'built'
    }
    catch {
        $childRecord = @{ key = $ChildClass; file = ''; steps = @(); status = 'failed'; reason = $_.Exception.Message }
    }
    finally {
        Write-Output ('ZOORECORD ' + ($childRecord | ConvertTo-Json -Compress -Depth 4))
        Close-ZooWord -Instance $childWord
    }
    if ($childRecord['status'] -eq 'built') { exit 0 }
    exit 1
}

# -- the parent run: one bounded child process per class ------------------------------

$winword = Join-Path $env:ProgramFiles 'Microsoft Office\root\Office16\WINWORD.EXE'
if (-not (Test-Path -LiteralPath $winword)) { throw "WINWORD.EXE not found at $winword" }
$build = (Get-Item -LiteralPath $winword).VersionInfo.ProductVersion
$system = (Get-CimInstance Win32_OperatingSystem).Caption + ' ' + [System.Environment]::OSVersion.Version.ToString()
$day = (Get-Date).ToString('yyyy-MM-dd')
$before = @(Get-Process -Name WINWORD, EXCEL -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
# Two Office runs at once share one profile and one snapshot, so an open instance ends the
# run here, before anything is started or changed (T-04-128). It is never closed for the caller.
if ($before.Count -gt 0) { throw "Word or Excel is already open ($($before.Count) processes), so nothing is built" }

# Self healing: a snapshot that is still lying around belongs to a run that was killed
# before its restore could run. Such a state is repaired first and only then replaced,
# because a run must repair it instead of inheriting it.
Restore-ZooOptions -Path $optionSnapshot
$parentWord = Open-ZooWord
try {
    $saved = @{}
    foreach ($switch in $switches) {
        try { $saved[$switch] = [bool] $parentWord.Options.$switch }
        catch { Write-Output ("{""key"":""options"",""status"":""unknown"",""name"":""" + $switch + """}") }
    }
    try { $saved['AutoCorrectReplaceText'] = [bool] $parentWord.AutoCorrect.ReplaceText } catch { }
    # The snapshot is written before the first change, not after it.
    $saved | ConvertTo-Json -Compress | Set-Content -LiteralPath $optionSnapshot -Encoding UTF8
    Set-ZooOptionsFalse -Instance $parentWord
}
finally { Close-ZooWord -Instance $parentWord }

$hostExe = (Get-Process -Id $PID).Path
$built = 0
$timedOut = 0
$failed = 0
$script:exitCode = 0

try {
    $refusal = Set-ZooIdentity
    if ($refusal) {
        Write-Output (@{ key = 'identity'; status = 'refused'; reason = $refusal } | ConvertTo-Json -Compress)
        $script:exitCode = 1
        $failed = $order.Count
    }
    foreach ($key in @($order | Where-Object { -not $refusal })) {
        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        $stamp = [guid]::NewGuid().ToString('n')
        $outFile = Join-Path $env:TEMP ('zoo-child-' + $stamp + '-out.txt')
        $errFile = Join-Path $env:TEMP ('zoo-child-' + $stamp + '-err.txt')
        # A class delivers whole or not at all: the child writes into its own build
        # directory and only a class with status built has its files moved into $Out. The
        # reason is measured and not feared: on 2026-12-18 a run over nine classes
        # overwrote the frozen ci/zoo/files/stage_b_neutral.pdf, because that class
        # exports its PDF before the DOCX save that hung, and the file had to be fetched
        # back with git checkout. The parent creates the directory and the parent clears
        # it away, never the child: a hard killed child can clean up nothing any more,
        # and only the parent knows the result. The name is built from $key, which was
        # checked against $order above, and from a GUID of our own, never from foreign
        # input (T-OL6-01).
        $stage = Join-Path $env:TEMP ('zoo-stage-' + $key + '-' + $stamp)
        New-Item -ItemType Directory -Path $stage | Out-Null
        $arguments = @(
            '-NoProfile', '-ExecutionPolicy', 'Bypass',
            '-File', ('"' + $PSCommandPath + '"'),
            '-ChildClass', $key,
            '-Out', ('"' + $stage + '"'),
            '-Classes', ('"' + $Classes + '"')
        )
        $proc = Start-Process -FilePath $hostExe -ArgumentList $arguments -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput $outFile -RedirectStandardError $errFile
        # Windows PowerShell 5.1 reports a null ExitCode for a Start-Process object whose
        # handle was never cached, so the handle is touched once right after the start.
        [void] $proc.Handle
        $finished = $proc.WaitForExit($TimeoutSeconds * 1000)
        $watch.Stop()
        $record = $null
        if ($finished) {
            $recordLine = $null
            if (Test-Path -LiteralPath $outFile) {
                foreach ($line in @(Get-Content -LiteralPath $outFile)) {
                    if ($line -like 'ZOORECORD *') { $recordLine = $line.Substring(10) }
                    elseif ($line.Trim()) { Write-Output $line }
                }
            }
            if ($recordLine) {
                $parsed = $recordLine | ConvertFrom-Json
                $record = @{}
                foreach ($property in $parsed.PSObject.Properties) { $record[$property.Name] = $property.Value }
            }
            else {
                $reason = 'the child ended without a record'
                if (Test-Path -LiteralPath $errFile) {
                    $text = Get-Content -LiteralPath $errFile -Raw
                    if ($text) { $reason = $text.Trim() }
                }
                $record = @{ key = $key; file = ''; steps = @(); status = 'failed'; reason = $reason }
            }
        }
        else {
            $record = @{ key = $key; file = ''; steps = @(); status = 'timeout'; reason = "no return within $TimeoutSeconds s" }
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 3
            # A COM activated WINWORD.EXE is a child of the DCOM launcher and not of the
            # killed PowerShell, so killing the child does not kill Word. The classes run
            # strictly serially and the parent holds no instance while a class runs, so
            # every process outside the baseline belongs to the dead child.
            $strays = @(Get-ZooStrays -Baseline $before)
            foreach ($stray in $strays) {
                Write-Output ("{""key"":""cleanup"",""status"":""killed"",""process"":""" + $stray.ProcessName + """,""id"":" + $stray.Id + "}")
                Stop-Process -Id $stray.Id -Force -ErrorAction SilentlyContinue
            }
        }
        if ($record['status'] -eq 'built') {
            # Moved is the CONTENT of the build directory and not the file entry of the
            # record: neutral_stage_b names two files in one text field, and a class that
            # writes two files in the future may not silently leave one of them behind.
            try {
                foreach ($item in @(Get-ChildItem -LiteralPath $stage -File)) {
                    Move-Item -LiteralPath $item.FullName -Destination (Join-Path $Out $item.Name) -Force
                }
            }
            catch {
                # A half moved class is a finding, not a success.
                $record['status'] = 'failed'
                $record['reason'] = 'the built files could not be moved out of the build directory: ' +
                    $_.Exception.Message
            }
        }
        # Timeout or failure: nothing is moved and the directory goes, content and all.
        Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
        $record['elapsed'] = [math]::Round($watch.Elapsed.TotalSeconds, 1)
        $record['tool'] = 'Microsoft Word'
        $record['version'] = $build
        $record['os'] = $system
        $record['built'] = $day
        $record['recipe'] = 'recipes/stage_b.md'
        Write-Output ($record | ConvertTo-Json -Compress -Depth 4)
        switch ($record['status']) {
            'built' { $built++ }
            'timeout' { $timedOut++ }
            default { $failed++ }
        }
        Remove-Item -LiteralPath $outFile, $errFile -Force -ErrorAction SilentlyContinue
    }
    # One line a reader cannot miss, because a silent run is what this change is about.
    Write-Output ('{"key":"total","entries":' + $order.Count + ',"built":' + $built +
        ',"timeout":' + $timedOut + ',"failed":' + $failed + '}')
    if (($timedOut + $failed) -gt 0) { $script:exitCode = 1 }
}
finally {
    # Nested, so a restore of the switches that fails cannot leave the identity behind.
    try { Restore-ZooOptions -Path $optionSnapshot }
    finally { Restore-ZooIdentity }
    Start-Sleep -Seconds 3
    # A hidden instance left standing is a finding, not a detail: it keeps a lock on
    # the built file and the next run would read a half written package.
    $after = @(Get-ZooStrays -Baseline $before)
    foreach ($leftover in $after) {
        Write-Output ("{""key"":""cleanup"",""status"":""leftover"",""process"":""" + $leftover.ProcessName + """,""id"":" + $leftover.Id + "}")
        Stop-Process -Id $leftover.Id -Force -ErrorAction SilentlyContinue
    }
    Get-ChildItem -LiteralPath $env:TEMP -Filter 'zoo-z*-source.png' -ErrorAction SilentlyContinue |
        Remove-Item -Force -ErrorAction SilentlyContinue
    # A build directory left standing belongs to a class that was killed, and it holds
    # the half written file that must never reach ci/zoo/files.
    Get-ChildItem -LiteralPath $env:TEMP -Filter 'zoo-stage-*' -Directory -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

# The exit must happen after the finally block has run, so the code is set in the loop
# and the script ends here and nowhere else.
exit $script:exitCode
