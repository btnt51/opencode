# M4.03.b shared public formatter corpus v1.0.1

ConfigfileONLYJSONobject {"formatter":false|true|MAP}. False disables;trueoriginalbuiltins;this10-casecorpusMAPuniqueextensions. Entryoptionalfieldsdisabled:boolean,command:string[],extensions:string[],environment:string-map. Noambientcfg. InheritedALLcommandsFMT_LOG=ABS_LOG,FMT_VALUE=INHERITED;upperentriesoverrideFMT_VALUE=FORMATTER_ENV. Every invocation appendsJSONL BEFOREmodeaction: {mode, target:absolute, cwd:absolute, value:FMT_VALUE}. Otherexecutionfieldsnonnormative. No incorrectlyexecuteddisabled/secondmayhidebyfailingbeforelog.

Use ordinarygeneratedPythonformatter (ABS_PYTHON/sys.executable, ABS_SCRIPT), realconfiguredcommands. Scriptreadsfilenameargv,notstdin. Stdout/stderrmaycontainmarkersbutaren'ttoolcontent. Modes:
upper:readUTF8/removeleadingBOMs/CRLF→LF/uppercase/writeUTF8withoutBOM/exit0.
first:writeFIRST\n/exit0. second:writeSECOND\n/exit0.
reject:nomutation/exit23. partial:writePARTIAL\n withoutBOM/exit23.

MAP DECLARATIONORDER (commandargs [ABS_PYTHON,ABS_SCRIPT,MODE,"$FILE"]):
upper extensions[.fmt],modeupper,env{FMT_VALUE:FORMATTER_ENV,FMT_LOG:ABS_LOG};
disabled disabledtrue,extensions[.off],modeupper,noconfigenvoverride;
first extensions[.order],modefirst,envFMT_LOG;
second extensions[.order],modesecond,envFMT_LOG;
reject extensions[.fallback],modereject,envFMT_LOG;
fallback extensions[.fallback],modeupper,envFMT_LOG+FMT_VALUEFORMATTER_ENV;
partial extensions[.partial],modepartial,envFMT_LOG.
AllentriesuseexplicitactualJSONkeys(command/extensions/environment/disabled), no abbreviatedfixtureinput.

##10 independentlyreset cases (relativeliteralpaths)

1 write absent create.fmt contentbefore\n→BEFORE\n;logupper.
2 write existingBOM+old\r\n bom.fmt contentbefore\r\n→oneBOM+BEFORE\n;upper.
3 edit edit.fmt before\nrest\n oldStringbefore/newStringchanged→CHANGED\nREST\n;upper;patchchangesBOTHlines.
4 edit edit-bom.fmt BOM+one\r\ntwo\r\n oldone/newchanged→oneBOM+CHANGED\nTWO\n;upper.
5 write disabled.off raw\n→raw\n;NOlog.
6 write unmatched.plain raw\n→raw\n;NOlog.
7 write ordered.order raw\n→FIRST\n;firstonly,neversecond.
8 edit fallback.fallback before\n oldbefore/newchanged→CHANGED\n;rejectthenupper;toolsuccess.
9 write existingBOM+old\n partial.partial contentraw\n→PARTIAL\n WITHOUTBOM;partialonly;toolsuccess.
10 edit invalid.fmt keep\n oldabsent/newchanged→unchanged,NOlog,NO_MATCH+freshNEXT_DONE.

Allnewwritecasesexcept2/9startabsent;editcasesexistingasdeclared. InheritedvalueINHERITED forfirst/reject/partial;upperFORMATTER_ENV. Alllogs exacttarget/projectcwd. Script/config/logownedresources:script/configunchanged,logonlyauxmutation;emptylogresetEACHside/case. Keepfixtures/config/scriptoutside resetdanger, recordfullrecipesandactualpaths;Rootneedsindependentreplay.

RegisteredServiceexecution:matchingextensions/declarationorder/firstexit0stops,nonzeroorunspawnabletryNext;cwdproject,argvnofakeShell,$FILEabsolute. Successfulformat repairsrequiredBOMevenifcommandremovedit;falsepreservespartialfilechangesWITHOUTsuccessBOMrepair. Finaldiff originalBOM-freebody→actualfinalBOM-freebody;Sourcecomparisonexactmetadatafilespatch/counts. M4.03.a BOMrules:patchstructureLF,payloadCRretained,noLFmarkerconventional;applytoBOM-freedecodedtext,restoreseparateBOMforactualbytecomparison.

Writeoutputs/existed/modelcontentunchangedbyformatting. Editmetadata.files ==output.files;replacements1 forcases3/4/8. Case10errorNO_MATCH message 'Could not find oldString in invalid.fmt. It must match exactly, including whitespace and indentation.' output{type:error,code:NO_MATCH,message},contentmessage,isErrortrue.

All10Native and10realregisteredOriginalwrite/editcalls required;SourceROOTHtoolsTRUE/steps2/explicitfixturepermissions/title+compactiondisabled. Sourceprofilemergesformattermapand SAMEinheritedFMT_LOG/FMT_VALUE. Infrastructure/RPCfailureskeepbridgeclassification,notformattedfalse. No fullconfigdiscovery/sandbox/plugincoverageclaim;thisclosesformatterseaminM4.03, largerM5/M6remain.
