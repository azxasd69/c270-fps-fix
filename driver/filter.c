#include <ntddk.h>
#include <wdf.h>
#include <usb.h>
#include <usbioctl.h>
#include "limit.h"
DRIVER_INITIALIZE DriverEntry;
EVT_WDF_DRIVER_DEVICE_ADD CameraAdd;
EVT_WDF_IO_QUEUE_IO_INTERNAL_DEVICE_CONTROL Control;
EVT_WDF_REQUEST_COMPLETION_ROUTINE Completed;
NTSTATUS DriverEntry(PDRIVER_OBJECT driver, PUNICODE_STRING registry) {
    WDF_DRIVER_CONFIG cfg;
    WDF_DRIVER_CONFIG_INIT(&cfg,CameraAdd);
    return WdfDriverCreate(driver,registry,WDF_NO_OBJECT_ATTRIBUTES,&cfg,WDF_NO_HANDLE);
}
NTSTATUS CameraAdd(WDFDRIVER driver, PWDFDEVICE_INIT init) {
    WDFDEVICE device;
    WDF_IO_QUEUE_CONFIG cfg;
    NTSTATUS st;
    UNREFERENCED_PARAMETER(driver);
    WdfFdoInitSetFilter(init);
    st=WdfDeviceCreate(&init,WDF_NO_OBJECT_ATTRIBUTES,&device);
    if (!NT_SUCCESS(st)) return st;
    WDF_IO_QUEUE_CONFIG_INIT_DEFAULT_QUEUE(&cfg,WdfIoQueueDispatchParallel);
    cfg.PowerManaged=WdfFalse;
    cfg.EvtIoInternalDeviceControl=Control;
    return WdfIoQueueCreate(device,&cfg,WDF_NO_OBJECT_ATTRIBUTES,WDF_NO_HANDLE);
}
void Control(WDFQUEUE q,WDFREQUEST req,size_t outlen,size_t inlen,ULONG code) {
    WDFIOTARGET target=WdfDeviceGetIoTarget(WdfIoQueueGetDevice(q));
    WDF_REQUEST_SEND_OPTIONS opt;
    PURB watch=NULL;
    UNREFERENCED_PARAMETER(outlen);
    UNREFERENCED_PARAMETER(inlen);
    if (code==IOCTL_INTERNAL_USB_SUBMIT_URB) {
        PURB u=(PURB)IoGetCurrentIrpStackLocation(WdfRequestWdmGetIrp(req))->Parameters.Others.Argument1;
        if (u && u->UrbHeader.Function==URB_FUNCTION_GET_DESCRIPTOR_FROM_DEVICE &&
            u->UrbHeader.Length>=sizeof(struct _URB_CONTROL_DESCRIPTOR_REQUEST) &&
            u->UrbControlDescriptorRequest.DescriptorType==USB_CONFIGURATION_DESCRIPTOR_TYPE &&
            u->UrbControlDescriptorRequest.Index==0 &&
            u->UrbControlDescriptorRequest.TransferBuffer &&
            !u->UrbControlDescriptorRequest.TransferBufferMDL &&
            u->UrbControlDescriptorRequest.TransferBufferLength>=sizeof(original)+18)
            watch=u;
    }
    WdfRequestFormatRequestUsingCurrentType(req);
    WDF_REQUEST_SEND_OPTIONS_INIT(&opt,WDF_REQUEST_SEND_OPTION_SEND_AND_FORGET);
    if (watch) WdfRequestSetCompletionRoutine(req,Completed,watch);
    if (!WdfRequestSend(req,target,watch?NULL:&opt))
        WdfRequestComplete(req,WdfRequestGetStatus(req));
}
void Completed(WDFREQUEST req,WDFIOTARGET target,PWDF_REQUEST_COMPLETION_PARAMS params,WDFCONTEXT ctx) {
    PURB u=(PURB)ctx;
    UNREFERENCED_PARAMETER(target);
    if (NT_SUCCESS(params->IoStatus.Status) && USBD_SUCCESS(u->UrbHeader.Status))
        LimitFrames(u->UrbControlDescriptorRequest.TransferBuffer,u->UrbControlDescriptorRequest.TransferBufferLength);
    WdfRequestCompleteWithInformation(req,params->IoStatus.Status,params->IoStatus.Information);
}
